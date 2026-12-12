# WrathAI model evaluation

**Status: no quality evaluation has been done.** The only checks are the smoke tests in `tests/wrathai/integration.py`
(counting to five, recalling a name and colour from an earlier turn, forgetting after reset). They show the plumbing and
the model work together; they say nothing about accuracy, reasoning, coding ability, multilingual quality or safety.

Planned before any model is called "recommended": a fixed, versioned prompt set per role (general Q&A, summarization,
coding, instruction following), scored against references or by blind comparison, run on the same machine for every
candidate, results saved in the repository with the runtime commit and model hash. Until then, do not rely on WrathAI's
answers for anything important.
