import os
import torch
from transformers import AutoTokenizer, AutoModel
import faiss
import numpy as np

# UniXcoder is trained with a contrastive objective, so natural-language
# questions and code land in the same space (CodeBERT is not, and returns
# essentially the same neighbours for every query). Override with EMBED_MODEL.
DEFAULT_MODEL = os.environ.get("EMBED_MODEL", "microsoft/unixcoder-base")

# Decoder-based retrieval models: last-token pooling plus the instruction
# prefixes they were trained with (query side / code side). Plain transformers
# architectures only - nothing here needs trust_remote_code.
INSTRUCT_MODELS = {
    "jinaai/jina-code-embeddings-0.5b": ("Find the most relevant code snippet given the following query:\n",
                                         "Candidate code snippet:\n"),
}


class EmbeddingEngine:
    def __init__(self, model_name=DEFAULT_MODEL):
        self.model_name = model_name
        self.query_prefix, self.doc_prefix = INSTRUCT_MODELS.get(model_name, ("", ""))
        self.last_token = model_name in INSTRUCT_MODELS
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name, dtype=torch.float32)
        self.model.eval()
        self.dimension = self.model.config.hidden_size
        self.reset()

    def reset(self):
        """Clear the index (called before re-indexing a repository)."""
        # Inner product on L2-normalised vectors == cosine similarity.
        self.index = faiss.IndexFlatIP(self.dimension)
        self.id_mapping = {}  # Maps FAISS integer ID to string ID
        self.current_id = 0

    def get_embedding(self, text):
        return self.get_embeddings([text])[0]

    def get_embeddings(self, texts, batch_size=16, prefix=None):
        """Generate L2-normalised embeddings for a batch of snippets."""
        prefix = self.doc_prefix if prefix is None else prefix
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = [prefix + t for t in texts[i:i + batch_size]]
            inputs = self.tokenizer(batch, return_tensors="pt", truncation=True,
                                    max_length=512, padding=True)
            with torch.no_grad():
                outputs = self.model(**inputs)
                mask = inputs["attention_mask"]
                if self.last_token:
                    # Last real token of each sequence (works for left or right padding)
                    last = mask.shape[1] - 1 - mask.flip(dims=[1]).argmax(dim=1)
                    pooled = outputs.last_hidden_state[torch.arange(mask.shape[0]), last]
                else:
                    # Mean pooling over real tokens only (mask out padding)
                    m = mask.unsqueeze(-1).float()
                    pooled = (outputs.last_hidden_state * m).sum(dim=1) / m.sum(dim=1).clamp(min=1)
                emb = torch.nn.functional.normalize(pooled.float(), dim=-1)
            all_embeddings.append(emb.numpy())
        return np.vstack(all_embeddings).astype("float32")

    def add_batch_to_index(self, str_ids, texts):
        """Embed and index a batch of snippets."""
        self.index.add(self.get_embeddings(texts))
        for str_id in str_ids:
            self.id_mapping[self.current_id] = str_id
            self.current_id += 1

    def add_to_index(self, str_id, text):
        self.add_batch_to_index([str_id], [text])

    def search(self, query, top_k=5):
        """Search the FAISS index; similarity is cosine in [-1, 1] (mostly 0..1)."""
        if self.index.ntotal == 0:
            return []
        query_2d = self.get_embeddings([query], prefix=self.query_prefix)
        sims, indices = self.index.search(query_2d, min(top_k, self.index.ntotal))
        results = []
        for sim, idx in zip(sims[0], indices[0]):
            if idx != -1:
                results.append({"id": self.id_mapping[int(idx)],
                                "similarity": float(max(sim, 0.0))})
        return results

    # -- persistence -------------------------------------------------------
    def save(self, path):
        faiss.write_index(self.index, os.path.join(path, "faiss.index"))
        return {"id_mapping": {str(k): v for k, v in self.id_mapping.items()},
                "current_id": self.current_id, "model_name": self.model_name}

    def load(self, path, meta):
        if meta.get("model_name") != self.model_name:
            return False
        self.index = faiss.read_index(os.path.join(path, "faiss.index"))
        self.id_mapping = {int(k): v for k, v in meta["id_mapping"].items()}
        self.current_id = meta["current_id"]
        return True
