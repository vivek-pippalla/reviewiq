# Third-party notices

The MIT license in LICENSE applies to original ReviewIQ code. Dependencies,
models and datasets retain their own licenses. No external model weights,
training datasets or dependency binaries are included in this source release.
Keep upstream license/copyright notices when separately redistributing them;
this attribution summary does not replace their license texts.

| Component | Upstream license / attribution |
| --- | --- |
| FastAPI, SQLAlchemy, Alembic, Pydantic, PyJWT, HTTPX, redis-py, spaCy | MIT; respective upstream projects |
| Starlette, Uvicorn, python-multipart, pypdf | BSD-3-Clause; respective upstream projects |
| RQ | BSD-2-Clause; RQ contributors |
| argon2-cffi, Streamlit, TensorFlow, Transformers, SentencePiece | MIT (argon2-cffi); Apache-2.0 (remaining projects) |
| PyTorch | BSD-3-Clause; PyTorch contributors |
| psycopg | LGPL-3.0; Psycopg developers |
| Python | Python Software Foundation license |
| PostgreSQL / pgvector | PostgreSQL license; respective projects |
| Redis 7.4 server | RSALv2 or SSPLv1; distinct from the MIT redis-py client |
| Debian / Alpine base-image contents | Multiple package-specific licenses; retain packaged notices when distributing images |

Model attribution (downloaded/provisioned separately):

- [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B): Qwen, Apache-2.0.
- [Qwen2.5:3b](https://ollama.com/library/qwen2.5:3b): Qwen Research License Agreement; do not treat the 3B tag as Apache-2.0.
- [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2): Sentence Transformers, Apache-2.0.
- [deberta-v3-base-absa-v1.1](https://huggingface.co/yangheng/deberta-v3-base-absa-v1.1): yangheng, MIT publisher designation.
- [FLAN-T5-small](https://huggingface.co/google/flan-t5-small): Google, Apache-2.0; disabled production fallback. This does not clear the separately fine-tuned checkpoint or its training data.
- spaCy English parser data: separate model package notices apply; model cache is excluded.
- Legacy BiLSTM/tokenizer and Amazon-derived training material: redistribution clearance remains unresolved; excluded from publication.

Demo CSVs, policies and screenshots/recording use project-authored synthetic
material, as recorded in docs/ai/DATA_CARD.md. Pins are in backend/uv.lock,
backend/requirements-nlp.txt and frontend/requirements.txt. Transitive packages
retain their own notices; this is not clearance to redistribute bundled images.
