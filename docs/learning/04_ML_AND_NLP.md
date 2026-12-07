# ML and NLP in ReviewIQ

**Preprocessing and legacy BiLSTM.** A tokenizer maps words to IDs. Out-of-vocabulary inputs use the stored tokenizer’s rules. The release uses the paired tokenizer and Keras artifact, verifies expected hashes, cleans text and uses post-padding and post-truncation to 320 IDs. In an LSTM, a typical cell updates memory as `c_t = f_t ⊙ c_(t−1) + i_t ⊙ g_t`, where the forget and input gates control retained and new information. Bidirectionality gathers context from both directions. A sigmoid `σ(z)=1/(1+exp(−z))` supports a 0.5 decision threshold. Binary cross-entropy `−[y log(p)+(1−y) log(1−p)]` is a learning concept here. The current code performs inference and does not establish training outcomes. Inspect `clean_review_text`, `pad_sequences_post`, `SafeTokenizerUnpickler` and `BiLSTMPredictor` in [sentiment.py](../../backend/app/sentiment.py).

**Transformer roles.** A token sequence is represented with contextual vectors. Standard attention computes `softmax(QKᵀ/√d_k)V`, where scaling keeps large dot products from dominating softmax. Encoder representations support classification or embedding. Autoregressive models predict the next token conditioned on earlier tokens. The formula explains the family of models, rather than specifying every architecture detail. MiniLM produces retrieval embeddings, DeBERTa classifies aspect-conditioned text and Qwen generates structured choices or text. See [embeddings.py](../../backend/app/embeddings.py), [nlp_runtime.py](../../nlp_runtime.py) and the [model card](../ai/MODEL_CARD.md).

| Task | Implemented choice and rationale | Fallback, alternative or limit |
| --- | --- | --- |
| Aspect sentiment | Local Qwen3.5:2b extracts targets and polarity with evidence validation in [absa_component.py](../../absa_component.py). Compare “clear sound, poor battery.” | spaCy plus DeBERTa via [absa.py](../../absa.py) and the local runtime serves as fallback. Rules or lexicons alone are simpler but struggle with context. Neither path carries independently established accuracy. |
| Overall sentiment | Preserve the native binary score, then apply a separate ABSA evidence balance rule. The mixed threshold is 0.35 for minority polar evidence share. | If polarity counts are 6 positive and 4 negative, the minority share is 0.4. The resolver also applies evidence eligibility and reliability checks. A trained multiclass classifier would need independently labeled data. |
| Review summary | Qwen3.5:2b handles reviews longer than 15 words. A review at or below 15 words passes through without a model call. Invalid provider output or failure can preserve the source with attempted provenance. [summary_component.py](../../summary_component.py) | FLAN is a historical optional path disabled in the release [Compose file](../../compose.yaml). Source passthrough protects fidelity at the expense of compression. |
| Embedding | Pinned MiniLM yields 384-dimensional vectors using masked mean pooling and L2 normalization. | Stronger encoders may require more memory and a fresh index. Similarity is not proof a passage supports a claim. |

**Interview question:** Why store both native and resolved sentiment? They answer different questions and use different evidence. A binary score stays attributable to the BiLSTM, while mixed is a transparent heuristic. The exact historical training subset and held-out results are unavailable. See the [data card](../ai/DATA_CARD.md).

## Worked model mechanics: theory versus verified implementation

These equations teach model families, not unavailable historical training results. ReviewIQ verifies its tokenizer/artifact pair, 320 positions, binary output and allowed layer families; this guide does not infer hidden widths or training hyperparameters.

`clean_review_text` strips HTML, removes non-ASCII letters except whitespace, and lowercases. `<b>Great</b> battery!` becomes `great battery`. Punctuation removal can join words; non-English characters lose information. The stored tokenizer supplies vocabulary IDs, OOV ID 1 and a 10,000-word vocabulary contract. Toy IDs `[2,3]` become `[2,3,0,...]`, with input shape `(B,320)`. An embedding table `(V,d)` maps these to `(B,320,d)`. Changing vocabulary IDs breaks the learned lookup even if shapes still match. See `clean_review_text`, `pad_sequences_post` and `BiLSTMPredictor` in [sentiment.py](../../backend/app/sentiment.py).

A basic RNN updates `h=tanh(Wx+Uh_previous+b)`. Repeated gradient multiplication can vanish or explode. LSTM memory introduces gated additive updates:

```text
i = sigmoid(Wi [h_previous,x] + bi)
f = sigmoid(Wf [h_previous,x] + bf)
g = tanh(Wg [h_previous,x] + bg)
c = f*c_previous + i*g
o = sigmoid(Wo [h_previous,x] + bo)
h = o*tanh(c)
```

For scalar `c_previous=0.8,f=0.5,i=0.25,g=0.4`, new memory is `0.5`; with `o=0.8`, hidden output is approximately `0.370`. A BiLSTM runs in both directions; concatenation commonly gives `2h` features. That is general theory, not a claim about every saved layer shape. ReviewIQ verifies allowlisted Keras layers and hashes and loads with `compile=False`.

Binary output uses `p=sigmoid(z)`; `z=0` yields 0.5, classified positive by ReviewIQ. Binary cross-entropy is `-[y log(p)+(1-y)log(1-p)]`: label 1 and p=0.8 give about 0.223. Training uses gradients to reduce average loss; inference uses fixed weights. Validation selects settings; an untouched test assesses generalization. Repeated tuning against a test contaminates it. Dropout regularizes training and is disabled for ordinary inference. Calibration asks whether cases assigned 0.8 are correct about 80% of the time. A sigmoid alone establishes no calibration. The exact original sample and independent held-out quality remain unavailable.

## Transformers, DeBERTa and their boundaries

For token matrix `X` of shape `(T,d)`, learned projections produce Q, K and V. Attention is `softmax(QKᵀ/sqrt(d_k))V`, with softmax over keys. Equal scores `[0,0]` yield weights `[0.5,0.5]`; values `[2,0]` and `[0,2]` combine into `[1,1]`. Multiple heads learn different projections, concatenate their outputs and project back. Residual additions retain earlier features; normalization stabilizes activations; position-wise feed-forward layers add nonlinear transformations. Position information distinguishes ordering because attention alone does not encode it. Encoders inspect bidirectional context; autoregressive generation masks future positions and predicts successive tokens.

DeBERTa's disentangled attention separates content and relative-position representations and includes their interactions in attention scoring. This explains the model family, not custom ReviewIQ attention code. ReviewIQ loads the pretrained classifier and invokes it. MiniLM supplies token features for sentence pooling; Qwen generates text or structured selections. Larger encoders or task fine-tuning need independent labels and resource evaluation; no improvement is assumed here.

## Actual ABSA extraction and aggregation

`absa_component.Analyzer` coordinates Qwen primary extraction and evidence validation with traditional fallback. The fallback [absa.py](../../absa.py) works as follows:

1. `_extract_from_doc` parses noun chunks, selects nominal roots/compounds, rejects generic targets and preserves mention offsets.
2. `_token_key` lemmatizes/casefolds tokens and applies small aliases (`display` → `screen`). It is not a closed product taxonomy.
3. `_sentence_spans` and `_clause_spans` isolate contexts. `_is_oblique_mention` excludes contextual mentions. Pronoun/ellipsis inheritance requires a unique antecedent; ambiguous targets are not guessed.
4. `classify_evidence(context, aspect)` tokenizes a text pair, truncates at 512 tokens, runs DeBERTa without gradients and maps argmax through checkpoint labels. Exceptions become unknown evidence and partial status.
5. `aggregate` returns mixed when positive and negative coexist; otherwise priority is positive, negative, neutral, unknown. Exact evidence offsets remain attached.

Supplied-label example, not a new inference result: positive and negative screen passages yield mixed screen sentiment; positive plus neutral yields positive. The separate whole-review resolver needs successful BiLSTM inference. It counts polar evidence units, including aspect-label substitutes when spans are absent, and marks mixed at minority share ≥0.35. Six positive and four negative units yield 0.4. Failed ABSA preserves native binary output; unavailable BiLSTM remains unavailable. Parser mistakes, implicit targets and classifier truncation remain limitations. Lexicons are simpler but weaker on attribution and negation.

Exercise: aggregate `[neutral,unknown]` and `[positive,negative,neutral]`. Solutions: neutral and mixed. Explain why this is not the whole-review 0.35 rule. Follow-up: repeated evidence can affect count balance; it is a heuristic, not calibrated confidence.

## Summary failure trace

`summary_component.Summarizer` bypasses inference at 15 words or fewer. Longer text uses Qwen in release Compose. Failed or unusable output preserves source text with explicit status and attempted-provider provenance. FLAN implementation exists but Compose disables it. Compression can omit facts; fluent generation is not proof of fidelity. Passthrough sacrifices compression to preserve source. Exercise: a timeout on a 20-word review must retain original text and a failed attempt record, not be described as a successful model summary. Inspect `Attempt`, `Result` and `Summarizer` in [summary_component.py](../../summary_component.py).
