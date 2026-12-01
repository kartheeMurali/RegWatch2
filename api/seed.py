"""Seed script to populate policies, controls, FAISS index, and optionally run sample ingestion."""
import argparse
import logging
from api.database import Base, SessionLocal, engine
from api.pipeline import ensure_seed_policies_and_controls, run_pipeline
from api.vector_store import VectorIndexManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("regwatch.seed")


def seed_all(run_samples: bool = True) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        vstore = VectorIndexManager()
        p_cnt, c_cnt = ensure_seed_policies_and_controls(db, vstore)
        logger.info("Seeded policies=%d, controls=%d", p_cnt, c_cnt)
        if run_samples:
            result = run_pipeline(db, vstore, use_samples=True)
            logger.info("Pipeline run summary: %s", result)
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed RegWatch SQLite DB and FAISS index")
    parser.add_argument("--policies-only", action="store_true", help="Only seed policies and controls without running PDF pipeline")
    args = parser.parse_args()
    seed_all(run_samples=not args.policies_only)
