Build a workflow named agentic_rag_qa_synthesis for Agentic RAG question-answer data synthesis and evaluation.

Shape: raw context -> atomic QA and answer-variant generation -> Golden answer alignment -> F1 evaluation.
Goal: from raw text, generate verifiable Q&A pairs and form quality signals usable for Agentic RAG training.

Steps (use these exact node names):
1. ReadContents - read the raw text in contents.
2. AtomicQAGenerator - extract/generate question, answer, refined_answer, and optional_answer from the text.
3. GoldenDocumentAnswerGenerator - generate or organize the golden standard answer based on the document.
4. AnswerEvaluator - compare the model answer with the golden document answer.
5. F1Scorer - compute the answer match score.
6. WriteRAGEvalDataset - save the QA, reference answers, and evaluation signals.

Requirements:
- The entry step ReadContents accepts the raw document text and the workflow runs end-to-end automatically after that single input; later steps must not prompt for input.
- AtomicQAGenerator produces one or more atomic QA items, each with question, answer, refined_answer, optional_answer. Answers must be grounded in and verifiable against the source text; do not invent facts.
- GoldenDocumentAnswerGenerator produces a golden document answer per atomic QA item, plus supporting evidence/spans from the source text where possible.
- AnswerEvaluator compares the candidate answer (prefer refined_answer, fall back to answer) against the golden document answer and records per-item judgments (correct/partial/incorrect, reason, matched/unmatched key points).
- F1Scorer computes token-level F1 (precision/recall/F1) between the candidate answer and the golden document answer, plus an overall aggregate score across items.
- WriteRAGEvalDataset writes a dataset artifact (JSONL/JSON) containing question, answer, refined_answer, optional_answer, golden answer, evaluation judgment, and F1 scores, and reports the output file path.
- No external LLM API keys should be required: implement the generation/extraction deterministically with rules/heuristics over the input text so the workflow runs offline and its outputs are reproducible.
- Use plain Python standard library unless a dependency is already available.