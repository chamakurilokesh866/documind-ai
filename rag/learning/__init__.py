"""Learning from users, the safe way (v15.1).

No live weight updates. Opted-in feedback and conversations are scrubbed of
personal data and stored (Supabase when configured, else local JSONL):

* online, without retraining: upvoted answers become a "learned answers"
  source that is boosted in retrieval; downvoted answers are demoted and
  evicted from the answer cache (rag/learning/learned.py, retriever.py);
* offline: scripts/export_feedback_dataset.py turns approved/corrected
  answers into SFT rows and thumbs-down + corrections into DPO pairs for
  the next Kaggle fine-tune (docs/LEARNING.md).
"""
from .pii import scrub, scrub_obj
from .service import LearningService, get_service, reset_service

__all__ = ["scrub", "scrub_obj", "LearningService", "get_service",
           "reset_service"]
