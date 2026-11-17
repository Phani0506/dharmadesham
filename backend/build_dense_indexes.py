"""
Build FAISS Dense Indexes for Ramayana and Mahabharata.
"""
import time
from pathlib import Path
from retriever import HybridRetriever

def main():
    backend_dir = Path(__file__).resolve().parent
    db_path = backend_dir / "scriptures.db"
    retriever = HybridRetriever(db_path=db_path)
    
    for scripture in ["RAMAYANA", "MAHABHARATA"]:
        idx_path = backend_dir / "indexes" / f"{scripture.lower()}_dense.index"
        if idx_path.exists():
            print(f"{scripture} dense index already exists at {idx_path}, skipping.")
            continue
        print(f"\nBuilding dense index for {scripture}...")
        t0 = time.time()
        retriever.build_dense_index(scripture, show_progress=True)
        print(f"Completed {scripture} in {time.time() - t0:.2f}s")

if __name__ == "__main__":
    main()

