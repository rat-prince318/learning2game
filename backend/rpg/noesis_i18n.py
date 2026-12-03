"""English localization catalog and runtime translation helpers for NOESIS MATRIX."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

DEFAULT_COURSE_TITLE_EN = "AIE1903 Intro to AI & LLM Engineering"

ARCHETYPE_ZH_TO_EN: dict[str, str] = {
    "概念与辨析型": "Concept & Distinction",
    "公式与定理型": "Formula & Theorem",
    "机制与流程型": "Mechanism & Pipeline",
    "因果与鉴别型": "Causality & Diagnosis",
    "文本与阐释型": "Text & Interpretation",
}

ARCHETYPE_EN_TO_ZH: dict[str, str] = {v: k for k, v in ARCHETYPE_ZH_TO_EN.items()}

ARCHETYPES_EN: list[str] = list(ARCHETYPE_ZH_TO_EN.values())


def normalize_lang(lang: str | None) -> str:
    return "en" if str(lang or "").strip().lower().startswith("en") else "zh"


def localize_archetype(arch: str, lang: str = "zh") -> str:
    if normalize_lang(lang) == "en":
        return ARCHETYPE_ZH_TO_EN.get(arch, arch if arch in ARCHETYPE_EN_TO_ZH else "Concept & Distinction")
    return ARCHETYPE_EN_TO_ZH.get(arch, arch)


def is_formula_or_mechanism(arch: str) -> bool:
    return arch in (
        "公式与定理型",
        "机制与流程型",
        "Formula & Theorem",
        "Mechanism & Pipeline",
    )


FACTIONS_EN: dict[str, dict[str, Any]] = {
    "lumina": {
        "name": "Lumina Vanguard",
        "en_name": "LUMINA VANGUARD",
        "mode_label": "Preview // Zero-Prerequisite Primer",
        "tagline": "Build clear mental models first, then enter tactical combat",
        "commander": "Linsi",
        "passive_name": "Foresight Shield",
        "passive_desc": "Foresight Shield (+3 Shield on your first battle at any unmastered node)",
        "ultimate_name": "Omni-Insight",
        "ultimate_en": "OMNI-INSIGHT",
        "ultimate_desc": "Omni-Insight (2 EN: on correct answer, heal 3 HP, deal +2 DMG, reveal intuition & eliminate 1 wrong option)",
    },
    "axiom": {
        "name": "Axiom Array",
        "en_name": "AXIOM ARRAY",
        "mode_label": "Deep Study // Rigorous Derivation",
        "tagline": "Master equations and mechanisms to forge a structured matrix",
        "commander": "Lucian",
        "passive_name": "Derivation Resonance",
        "passive_desc": "Derivation Resonance (+1 DMG on Formula/Mechanism nodes, stacking resonance per hit)",
        "ultimate_name": "Theorem Overdrive",
        "ultimate_en": "THEOREM OVERDRIVE",
        "ultimate_desc": "Theorem Overdrive (2 EN: on correct answer, deal 2x burst DMG and shatter all enemy shields)",
    },
    "arbiter": {
        "name": "Aegis Arbiter",
        "en_name": "AEGIS ARBITER",
        "mode_label": "Exam Sprint // Weakness Purge",
        "tagline": "Purge weakness rifts and chain high-crit exam strikes",
        "commander": "Karn",
        "passive_name": "Negentropy Verdict",
        "passive_desc": "Negentropy Verdict (2x Reputation from Weakness Rifts; Combo 2+ guarantees +2 Crit DMG)",
        "ultimate_name": "Entropy Execution",
        "ultimate_en": "ENTROPY EXECUTION",
        "ultimate_desc": "Entropy Execution (2 EN: deal piercing DMG equal to ATK + Combo*2 + current Shield)",
    },
}

ALLIES_EN: dict[str, dict[str, Any]] = {
    "sora": {
        "name": "Sora",
        "role": "Bio-Quantum & Cross-Disciplinary Analyst",
        "talent_name": "Cross-Domain Triage",
        "talent_en": "CROSS-DOMAIN TRIAGE",
        "assist_desc": "On a correct answer, restore 4 HP and immediately purify 1 Weakness Rift",
        "trial_questions": [
            {
                "id": "trial-sora-1",
                "difficulty": "easy",
                "prompt": "In cross-disciplinary LLM-assisted research, why must verifiable source citations be preserved alongside generated answers?",
                "options": [
                    "To shorten output length and save GPU memory",
                    "To verify factual claims against primary sources and prevent fluent hallucinations",
                    "To replace all wet-lab and empirical experiments",
                    "To force model outputs into raw binary encoding",
                ],
                "correct": 1,
                "hint": "Think about the biggest scientific risk when an LLM writes fluent, confident prose.",
                "explanation": "Grounded citations let researchers audit every claim against source passages and catch factual hallucinations.",
            },
            {
                "id": "trial-sora-2",
                "difficulty": "medium",
                "prompt": "Compared with using dense vector search or keyword search alone, what is the core advantage of Hybrid Search?",
                "options": [
                    "It keeps only the single most frequent word in a document",
                    "It combines semantic paraphrase recall with exact matching on technical terms, IDs, and symbols",
                    "It eliminates the need to chunk long documents",
                    "It directly increases the physical clock speed of the GPU",
                ],
                "correct": 1,
                "hint": "Semantic similarity and exact lexical matching have complementary strengths.",
                "explanation": "Dense embeddings capture paraphrases while sparse BM25 locks onto exact model names, formulas, and identifiers.",
            },
        ],
    },
    "orion": {
        "name": "Orion",
        "role": "Frontline Heavy Tactical Architect",
        "talent_name": "Aegis Phalanx",
        "talent_en": "AEGIS PHALANX",
        "assist_desc": "On a correct answer, gain 5 Logic Shield and counter for 2 piercing DMG",
        "trial_questions": [
            {
                "id": "trial-orion-1",
                "difficulty": "easy",
                "prompt": "In deep neural architectures, what core bottleneck does a residual connection \\(y = F(x) + x\\) solve?",
                "options": [
                    "It prevents vanishing gradients and optimization degradation so very deep networks train stably",
                    "It crops every input image down to a 1x1 pixel",
                    "It removes all nonlinearity from activation functions",
                    "It eliminates backpropagation during training",
                ],
                "correct": 0,
                "hint": "Consider what happens to gradients multiplied across dozens of layers without an identity highway.",
                "explanation": "The identity shortcut gives gradients an unimpeded path backward, preventing vanishing gradients and deep network degradation.",
            },
            {
                "id": "trial-orion-2",
                "difficulty": "medium",
                "prompt": "During autoregressive Transformer decoding, what is the primary benefit of deploying a KV Cache?",
                "options": [
                    "It doubles the size of the pretraining dataset",
                    "It caches past tokens' Keys and Values so each new token avoids recomputing prefix representations",
                    "It reduces GPU memory consumption to zero",
                    "It allows the decoder to peek at future ground-truth tokens",
                ],
                "correct": 1,
                "hint": "When generating token t, have the K and V vectors for tokens 1..t-1 already been computed?",
                "explanation": "KV Cache trades GPU memory for compute by storing prefix K/V tensors, cutting per-step attention cost from quadratic to linear.",
            },
        ],
    },
    "cmd_lumina": {
        "name": "Linsi",
        "role": "Lumina Vanguard Guest Commander",
        "talent_name": "Aurora Veil",
        "talent_en": "AURORA VEIL",
        "assist_desc": "On a correct answer, heal 3 HP, gain 3 Shield, and reveal intuition on the next turn",
        "trial_questions": [
            {
                "id": "trial-lumina-1",
                "difficulty": "easy",
                "prompt": "When previewing LLM fundamentals, which statement best describes the relationship between a Token and a natural-language word?",
                "options": [
                    "One token always equals exactly one complete English word",
                    "A token is the minimal unit produced by a tokenizer—it may be a whole word, subword root, punctuation mark, or character",
                    "Tokens can represent numbers only",
                    "Tokens exist only in computer vision tasks",
                ],
                "correct": 1,
                "hint": "Think about how BPE splits rare or compound words into smaller pieces.",
                "explanation": "Modern subword tokenizers (BPE/Unigram) split text into frequent words, subword fragments, characters, or punctuation.",
            },
            {
                "id": "trial-lumina-2",
                "difficulty": "medium",
                "prompt": "Why must a Transformer inject Positional Encoding into token embeddings?",
                "options": [
                    "Because pure self-attention is permutation-invariant and cannot distinguish word order without position signals",
                    "To inject random Gaussian noise into the weights",
                    "To cut vocabulary size in half",
                    "Because GPUs cannot read matrix row indices in parallel",
                ],
                "correct": 0,
                "hint": "Without position cues, how would self-attention tell 'dog bites man' apart from 'man bites dog'?",
                "explanation": "Self-attention scores all token pairs in parallel without inherent recurrence, so explicit positional information is essential.",
            },
        ],
    },
    "cmd_axiom": {
        "name": "Lucian",
        "role": "Axiom Array Guest Chief Architect",
        "talent_name": "Matrix Breaker",
        "talent_en": "MATRIX BREAKER",
        "assist_desc": "On a correct answer, shatter 4 enemy Shield and deal 3 precision DMG",
        "trial_questions": [
            {
                "id": "trial-axiom-1",
                "difficulty": "medium",
                "prompt": "What is the mathematical reason for dividing by \\(\\sqrt{d_k}\\) in Scaled Dot-Product Attention?",
                "options": [
                    "To force every output vector to have unit norm 1",
                    "To prevent dot-product variance from growing with \\(d_k\\), keeping softmax out of flat-gradient saturation",
                    "To turn matrix multiplication into elementwise addition",
                    "To force all attention weights to be strictly equal",
                ],
                "correct": 1,
                "hint": "What is the variance of the dot product of two independent d-dimensional unit-variance vectors?",
                "explanation": "For large \\(d_k\\), dot-product variance scales as \\(d_k\\); dividing by \\(\\sqrt{d_k}\\) restores unit variance and preserves healthy softmax gradients.",
            },
            {
                "id": "trial-axiom-2",
                "difficulty": "medium",
                "prompt": "When CLIP trains on a batch of \\(N\\) paired image-text samples, how many positive pairs exist in the \\(N \\times N\\) similarity matrix?",
                "options": [
                    "Only 1 pair",
                    "\\(N\\) matched pairs along the main diagonal, with the remaining \\(N^2 - N\\) off-diagonal entries serving as negatives",
                    "All \\(N^2\\) entries are positive pairs",
                    "2 randomly sampled pairs",
                ],
                "correct": 1,
                "hint": "Picture the N-by-N grid aligning image i with caption j.",
                "explanation": "CLIP maximizes similarity on the \\(N\\) diagonal true pairs while pushing down the \\(N^2 - N\\) mismatched off-diagonal pairs.",
            },
        ],
    },
    "cmd_arbiter": {
        "name": "Karn",
        "role": "Aegis Arbiter Guest Marshal",
        "talent_name": "Crimson Verdict",
        "talent_en": "CRIMSON VERDICT",
        "assist_desc": "On a correct answer, deal +4 piercing DMG and grant +1 Combo",
        "trial_questions": [
            {
                "id": "trial-arbiter-1",
                "difficulty": "hard",
                "prompt": "Which statement most accurately distinguishes when to use RAG versus Fine-tuning?",
                "options": [
                    "RAG excels at injecting dynamic, citeable external facts; fine-tuning excels at adapting style, output format, and domain reasoning habits",
                    "Fine-tuning synchronizes second-by-second stock prices in real time whereas RAG cannot",
                    "RAG permanently overwrites every neural weight inside the LLM",
                    "Fine-tuning requires zero training examples",
                ],
                "correct": 0,
                "hint": "Contrast an updatable external knowledge index against internal parameter behavior.",
                "explanation": "RAG supplies fresh, attributable evidence without retraining weights, while fine-tuning shapes model behavior, tone, and task conventions.",
            },
            {
                "id": "trial-arbiter-2",
                "difficulty": "hard",
                "prompt": "Which diagnosis regarding visual hallucinations in multimodal LLMs (such as LLaVA) is accurate?",
                "options": [
                    "Downsampling every image to 32x32 completely eliminates hallucinations",
                    "They often stem from strong language priors overriding visual evidence or fine details lost during visual token compression",
                    "Hallucinations occur only in text-only models, never in vision-language models",
                    "Raising sampling temperature guarantees 100% hallucination-free answers",
                ],
                "correct": 1,
                "hint": "What happens when statistical text habits outweigh blurry or compressed visual tokens?",
                "explanation": "Overpowering language co-occurrence priors and lossy visual encoding cause VLMs to fabricate objects or attributes absent from the image.",
            },
        ],
    },
    "vera": {
        "name": "Vera",
        "role": "Neutral Special-Ops Inquisitor Blade",
        "talent_name": "Scarlet Flash",
        "talent_en": "SCARLET FLASH",
        "assist_desc": "On a correct answer, deal +3 piercing DMG and immediately refund 1 Energy",
        "trial_questions": [
            {
                "id": "trial-vera-1",
                "difficulty": "medium",
                "prompt": "During Transformer Decoder training, what is the essential role of Causal Masking?",
                "options": [
                    "To block each position from attending to future tokens, keeping parallel training consistent with autoregressive inference",
                    "To cut input sequence length in half",
                    "To remove all LayerNorm operations",
                    "To force every attention head to share identical weights",
                ],
                "correct": 0,
                "hint": "When predicting word t+1, may the model peek at words t+1..L in the ground-truth target?",
                "explanation": "An upper-triangular \\(-\\infty\\) mask ensures position \\(t\\) attends only to positions \\(\\le t\\), preventing future token leakage.",
            },
            {
                "id": "trial-vera-2",
                "difficulty": "medium",
                "prompt": "In an industrial RAG pipeline, what is the primary value of adding a Cross-Encoder Reranking stage?",
                "options": [
                    "It performs deep token-level cross-attention over top-K retrieved candidates and the query, sharply boosting top-context precision",
                    "It replaces the tokenizer to process raw audio waveforms directly",
                    "It runs the entire million-document corpus through the LLM on every query",
                    "It compresses every embedding down to a single 1D scalar",
                ],
                "correct": 0,
                "hint": "Bi-encoder vector search is fast but shallow; Cross-Encoder is slower but deeply interactive.",
                "explanation": "Fast bi-encoder retrieval narrows millions of chunks to top-K, and a Cross-Encoder reranker scores query-passage pairs with fine precision.",
            },
        ],
    },
}

BOSSES_EN: dict[str, dict[str, Any]] = {
    "cipher": {
        "name": "Cipher Warden CIPHER-01",
        "title": "Representation & Neural Bastion Warden",
        "quote": "Until you master input spaces and gradient flow, none shall pass this sector.",
    },
    "arbiter_boss": {
        "name": "Zero Adjudicator ARBITER-09",
        "title": "Attention & Cross-Modal Alignment Arbiter",
        "quote": "Attention is order; contrastive alignment is truth—prove your matrix derivation.",
    },
    "architect": {
        "name": "Entropy Architect ARCHITECT-Ω",
        "title": "Multimodal & Autonomous Agent Apex Core",
        "quote": "Along the frontier between hallucination and retrieval, only verifiable reasoning endures.",
    },
}

BUILTIN_CHAPTERS_EN: dict[str, dict[str, Any]] = {
    "ch-1": {
        "name": "L1 Tokenization & Embeddings",
        "subtitle": "Tokenization, BPE, Dense Embeddings, Cosine Similarity & Context Window",
        "discipline": "Language Representation Foundations",
        "nodes": {
            "l1-n1": {
                "name": "Lexeme Beacon",
                "topic": "Tokenization Fundamentals",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Computers do not read raw letters—they process integer IDs. Tokenization acts like scanning barcodes: it slices sentences into small building blocks (tokens) and maps each block to a vocabulary ID.",
                    "core": "Tokenization segments raw text into a token sequence \\([t_1, t_2, \\dots, t_L]\\) and maps each token to an index \\(id \\in [0, |V|-1]\\). Granularity can be word-, character-, or subword-level; modern LLMs adopt subwords to balance vocabulary size against out-of-vocabulary (OOV) coverage.",
                    "example": "An English word like 'unbelievable!' may split into ['un', 'believ', 'able', '!'] (4 tokens), whereas rare Unicode symbols may split into multiple UTF-8 byte tokens.",
                    "pitfall": "Beginners often assume '1 token = 1 word'. In reality, spaces, punctuation, affixes, and rare characters all consume tokens, directly affecting API billing, context budgets, and character-counting tasks.",
                    "source": "AIE1903 Lecture 1 — Text Preprocessing & Tokenizer Design",
                },
                "questions": [
                    {
                        "id": "l1-n1-q1",
                        "prompt": "Why do modern LLMs favor Subword tokenization over pure Word-level tokenization?",
                        "options": [
                            "To force every sentence to have a fixed length of 100",
                            "To eliminate out-of-vocabulary (OOV) failures within a bounded vocabulary while avoiding overly long character sequences",
                            "To bypass the embedding layer completely",
                            "To support English words while ignoring all punctuation",
                        ],
                        "correct": 1,
                        "hint": "Compare the flaws of word-level vocabularies (UNK tokens) and character-level sequences (extreme length).",
                        "explanation": "Word vocabularies explode in size and suffer OOV errors, while character sequences are too long; subwords strike the optimal trade-off.",
                    },
                    {
                        "id": "l1-n1-q2",
                        "prompt": "Why do LLMs sometimes miscount letters in prompts like 'How many r's are in strawberry?'",
                        "options": [
                            "Because LLMs cannot represent the letter r",
                            "Because the model receives subword IDs that can pack several letters into a single token",
                            "Because Transformers lack multiplication operations",
                            "Because the context window is shorter than 10 characters",
                        ],
                        "correct": 1,
                        "hint": "Does the model see individual letters at its input layer, or packed subword IDs?",
                        "explanation": "Subword tokenizers pack common words or syllables into single IDs, hiding character boundaries from direct inspection.",
                    },
                ],
            },
            "l1-n2": {
                "name": "Subword Beacon",
                "topic": "Byte Pair Encoding (BPE)",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "BPE works like assembling frequent jigsaw pieces: starting from individual characters or bytes, it repeatedly glues together whichever adjacent pair appears most often across the corpus until the vocabulary reaches target capacity.",
                    "core": "During BPE training, adjacent symbol pair frequencies are counted across the corpus, and the most frequent pair \\((a,b)\\) is greedily merged into a new symbol \\(ab\\) until vocabulary size \\(|V|\\) is reached. Byte-level BPE (used in GPT) starts from all 256 raw bytes so any Unicode string encodes losslessly.",
                    "example": "If 'low', 'lower', and 'newest' appear frequently, BPE merges ('e','s')->'es', ('es','t')->'est', and ('l','o')->'lo'->'low', composing unseen words from shared morphemes.",
                    "pitfall": "Do not confuse BPE training with inference: at inference time, the tokenizer does not recount frequencies on user input—it deterministically applies the learned merge priority table.",
                    "source": "AIE1903 Lecture 1 — BPE & Byte-Level Tokenization",
                },
                "questions": [
                    {
                        "id": "l1-n2-q1",
                        "prompt": "During Byte Pair Encoding (BPE) tokenizer training, what is the core operation performed in each iteration?",
                        "options": [
                            "Randomly deleting half of the least frequent tokens",
                            "Finding the most frequent adjacent symbol pair in the corpus and merging it into a new vocabulary token",
                            "Sorting every sentence in alphabetical order",
                            "Updating byte values via gradient descent",
                        ],
                        "correct": 1,
                        "hint": "The name 'Byte Pair' points directly to greedy pair merging.",
                        "explanation": "BPE counts adjacent symbol pairs at each step and greedily merges the most frequent pair until reaching target vocabulary size.",
                    },
                    {
                        "id": "l1-n2-q2",
                        "prompt": "What is the decisive advantage of GPT-style Byte-level BPE over character-level BPE?",
                        "options": [
                            "Its base alphabet of 256 bytes losslessly covers every language and emoji without ever producing <UNK>",
                            "It requires no learned merge table at all",
                            "It compresses an entire book into a single token",
                            "It restricts input to 7-bit ASCII characters only",
                        ],
                        "correct": 0,
                        "hint": "Every UTF-8 string on Earth is ultimately a sequence of what?",
                        "explanation": "Starting from 256 UTF-8 bytes guarantees complete coverage of arbitrary multilingual text, symbols, and emojis with zero OOV.",
                    },
                ],
            },
            "l1-n3": {
                "name": "Embedding Mine",
                "topic": "Dense Word Embeddings",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "In a 50,000-word One-Hot representation, every word is an isolated island orthogonal to every other—'cat' and 'kitten' share zero overlap. Dense embeddings place words into a continuous semantic star map where related concepts live nearby.",
                    "core": "An embedding layer is a learnable lookup matrix \\(E \\in \\mathbb{R}^{|V| \\times d}\\) mapping discrete token IDs to continuous vectors \\(e_i \\in \\mathbb{R}^d\\). Semantic similarity and analogies emerge as geometric proximity and linear directions (e.g., \\(v_{\\text{king}} - v_{\\text{man}} + v_{\\text{woman}} \\approx v_{\\text{queen}}\\) ).",
                    "example": "In a 768-D or 4096-D space, 'cat' and 'kitten' sit close together far from 'differential equation'; vector search engines index these coordinates for semantic retrieval.",
                    "pitfall": "Static embeddings (like Word2Vec) assign a single fixed vector to polysemous words like 'apple' (fruit vs. tech firm), whereas Transformer layers produce contextualized representations adapted to surrounding words.",
                    "source": "AIE1903 Lecture 1 — Embedding Matrices & Semantic Geometry",
                },
                "questions": [
                    {
                        "id": "l1-n3-q1",
                        "prompt": "Compared with sparse One-Hot vectors, what is the fundamental advantage of Dense Embeddings?",
                        "options": [
                            "Their dimension always equals the full vocabulary size",
                            "They capture semantic similarity and geometric relationships in a low-dimensional continuous space instead of keeping all words orthogonal",
                            "They require zero training data to encode world knowledge",
                            "Each vector occupies only 1 bit of memory",
                        ],
                        "correct": 1,
                        "hint": "What is the dot product between any two distinct One-Hot vectors?",
                        "explanation": "One-Hot vectors are mutually orthogonal and high-dimensional; dense embeddings encode graded semantic similarity in compact continuous coordinates.",
                    },
                    {
                        "id": "l1-n3-q2",
                        "prompt": "If an LLM has vocabulary size \\(|V|=50{,}000\\) and hidden dimension \\(d=1024\\), approximately how many parameters are in its input Embedding Table?",
                        "options": [
                            "\\(50{,}000 + 1024 = 51{,}024\\)",
                            "\\(50{,}000 \\times 1024 = 5.12 \\times 10^7\\) (51.2M parameters)",
                            "\\(1024 \\times 1024\\)",
                            "Only 50,000 parameters",
                        ],
                        "correct": 1,
                        "hint": "Each of the |V| token IDs owns one row vector of length d.",
                        "explanation": "An embedding lookup matrix has shape \\(|V| \\times d\\), totaling \\(50{,}000 \\times 1024 = 51{,}200{,}000\\) parameters.",
                    },
                ],
            },
            "l1-n4": {
                "name": "Cosine Range",
                "topic": "Cosine Similarity Metric",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "To check whether two flashlights point in the same direction, brightness (vector length) does not matter—only the angle between their beams matters. Cosine similarity measures directional alignment between vectors.",
                    "core": "For vectors \\(a, b \\in \\mathbb{R}^d\\), cosine similarity is \\(\\cos(\\theta) = \\frac{a \\cdot b}{\\|a\\|_2 \\|b\\|_2} \\in [-1, 1]\\). When both vectors are L2-normalized (\\(\\|a\\|_2=\\|b\\|_2=1\\)), cosine similarity reduces identically to their dot product \\(a \\cdot b\\).",
                    "example": "Vectors \\(a=(1,1)\\) and \\(b=(10,10)\\) have a large Euclidean distance yet point along the exact same ray, giving \\(\\cos 0^\\circ = 1\\), while \\((1,0)\\) and \\((0,1)\\) are orthogonal with cosine 0.",
                    "pitfall": "If a vector database is configured for inner-product (IP) search without L2-normalizing embeddings first, high-norm vectors dominate rankings and distort true cosine similarity.",
                    "source": "AIE1903 Lecture 1 — Vector Similarity Metrics",
                },
                "questions": [
                    {
                        "id": "l1-n4-q1",
                        "prompt": "Given vectors \\(u=(3, 4)\\) and \\(v=(6, 8)\\), what is their cosine similarity \\(\\cos(u, v)\\)?",
                        "options": [
                            "0.5",
                            "1.0",
                            "0.0",
                            "5.0",
                        ],
                        "correct": 1,
                        "hint": "Notice that v = 2u—what is the angle between two collinear vectors pointing the same way?",
                        "explanation": "Since \\(v = 2u\\), the angle between them is \\(0^\\circ\\); cosine similarity depends only on direction, yielding 1.0.",
                    },
                    {
                        "id": "l1-n4-q2",
                        "prompt": "Why do vector databases routinely L2-normalize embeddings (\\(\\hat{v} = v / \\|v\\|_2\\)) before indexing?",
                        "options": [
                            "So cosine similarity simplifies to a fast dot product while eliminating vector magnitude bias",
                            "So all negative coordinates become positive",
                            "So 768-D vectors shrink down to 2D",
                            "Because dot products cannot be computed without normalization",
                        ],
                        "correct": 0,
                        "hint": "What does the cosine formula become when ||a|| = ||b|| = 1?",
                        "explanation": "On unit vectors, \\(\\cos(a,b) = \\hat{a}\\cdot\\hat{b}\\), avoiding repeated norm divisions at query time and ranking purely by angle.",
                    },
                ],
            },
            "l1-n5": {
                "name": "Phase Range",
                "topic": "Positional Encoding & RoPE",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "'Alice chased Bob' and 'Bob chased Alice' contain the exact same words with opposite meanings. Because Transformers read all tokens in parallel like cards spread on a table, each card needs a position stamp to preserve sequence order.",
                    "core": "Sinusoidal positional encoding adds multi-frequency waves \\(PE_{(pos,2i)}=\\sin(pos/10000^{2i/d})\\) and \\(\\cos\\) to embeddings. Modern LLMs (LLaMA, Qwen) adopt Rotary Position Embedding (RoPE), rotating 2D query/key pairs so \\(Q\\cdot K\\) naturally depends on relative distance \\(m - n\\).",
                    "example": "Under RoPE, the attention score between query at position \\(m\\) and key at position \\(n\\) is governed by their relative offset \\(m-n\\), enabling smoother long-context extrapolation.",
                    "pitfall": "Learned absolute position tables (such as early BERT's 512 limit) have no trained weights beyond maximum training length, whereas RoPE with scaling (NTK/YaRN) extends to much longer contexts.",
                    "source": "AIE1903 Lectures 1 & 3 — Absolute Positional Encoding & RoPE",
                },
                "questions": [
                    {
                        "id": "l1-n5-q1",
                        "prompt": "What happens if Positional Encoding is completely removed from a standard Transformer encoder?",
                        "options": [
                            "It treats sentences as permutation-invariant bags of words and cannot distinguish 'cat chases dog' from 'dog chases cat'",
                            "Its parameter count drops by 90%",
                            "It automatically turns into a convolutional network",
                            "All token embeddings collapse to zero",
                        ],
                        "correct": 0,
                        "hint": "Self-attention computes pairwise dot products with no built-in sequential recurrence.",
                        "explanation": "Without positional signals, self-attention is permutation-equivariant, losing all word-order syntax.",
                    },
                    {
                        "id": "l1-n5-q2",
                        "prompt": "What is a defining mathematical property of RoPE (Rotary Position Embedding) used in LLaMA and Qwen?",
                        "options": [
                            "It appends raw integer indices as text at the end of every prompt",
                            "It applies position-dependent rotations to Query and Key vectors so their inner product inherently encodes relative offset \\(m-n\\)",
                            "It adds position signals only to the final token of the vocabulary",
                            "It replaces multi-head attention completely",
                        ],
                        "correct": 1,
                        "hint": "RoPE rotates Q and K in 2D subspaces so their dot product depends on angle difference.",
                        "explanation": "Rotating paired coordinates yields \\((R_m q)^\\top (R_n k) = q^\\top R_{n-m} k\\), capturing relative distance directly inside dot-product attention.",
                    },
                ],
            },
            "l1-n6": {
                "name": "Horizon Fortress",
                "topic": "Context Window & Memory Bottlenecks",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "The context window is the size of an LLM's desk: every system instruction, retrieved passage, chat history turn, and generated reply must fit on it—and doubling the desk width quadruples pairwise full-attention compute.",
                    "core": "Context Window \\(L\\) is the maximum total tokens processed in one forward pass. Standard full self-attention scales as \\(O(L^2)\\) in compute and attention-matrix complexity, and ultra-long contexts also suffer 'Lost in the Middle' attention dilution.",
                    "example": "Expanding context from 4K to 32K (8x length) increases the \\(L \\times L\\) pairwise interaction grid by 64x, motivating FlashAttention, GQA, and targeted RAG.",
                    "pitfall": "Assuming 'a 128K context window makes RAG obsolete—just paste the whole textbook' ignores steep prefill latency, compute cost, and accuracy drops on buried middle facts.",
                    "source": "AIE1903 Lecture 1 — Context Scaling, Quadratic Cost & Lost-in-the-Middle",
                },
                "questions": [
                    {
                        "id": "l1-n6-q1",
                        "prompt": "In standard full self-attention, if input sequence length \\(L\\) quadruples (4x), by roughly what factor does pairwise attention score computation grow?",
                        "options": [
                            "2x",
                            "4x",
                            "16x (\\(O(L^2)\\) quadratic scaling)",
                            "It stays unchanged",
                        ],
                        "correct": 2,
                        "hint": "Every one of the L tokens computes dot products against all L tokens.",
                        "explanation": "Full self-attention evaluates an \\(L \\times L\\) interaction matrix (\\(O(L^2)\\)), so 4x sequence length incurs 16x pairwise compute.",
                    },
                    {
                        "id": "l1-n6-q2",
                        "prompt": "Even when an LLM supports a 128K context window, why do production systems still pair it with RAG instead of stuffing entire repositories into every prompt?",
                        "options": [
                            "Because 128K windows reject non-ASCII text",
                            "Stuffing everything inflates prefill latency and KV-cache cost while suffering attention dilution and 'Lost in the Middle' errors",
                            "Because RAG doubles the model's weight count",
                            "Because adding documents shrinks the model's maximum sequence limit",
                        ],
                        "correct": 1,
                        "hint": "Consider compute cost, time-to-first-token, and recall of facts buried mid-prompt.",
                        "explanation": "Massive prompts burn memory bandwidth, slow first-token latency, and dilute attention over irrelevant passages compared with focused retrieval.",
                    },
                ],
            },
        },
    },
    "ch-2": {
        "name": "L2 Deep Nets & Convolutions",
        "subtitle": "MLP Backprop, ReLU/GELU, CNN Receptive Fields, Residuals & Normalization",
        "discipline": "Deep Neural Network Foundations",
        "nodes": {
            "l2-n1": {
                "name": "Gradient Beacon",
                "topic": "MLP & Backpropagation",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Training a neural net is like tuning an archer's aim: forward propagation shoots an arrow and measures the miss (Loss), while backpropagation traces blame layer-by-layer via the chain rule so each weight knows how to adjust.",
                    "core": "An MLP alternates linear affine maps \\(z = Wx + b\\) with nonlinear activations \\(a = \\sigma(z)\\). Backpropagation applies the calculus chain rule \\(\\frac{\\partial \\mathcal{L}}{\\partial W^{(l)}} = \\frac{\\partial \\mathcal{L}}{\\partial z^{(l)}} (a^{(l-1)})^\\top\\) from top to bottom, reusing intermediate partials before an optimizer (SGD/AdamW) updates parameters.",
                    "example": "In classification, cross-entropy measures prediction error, backpropagation computes gradients for every layer, and gradient descent steps \\(W \\leftarrow W - \\eta \\nabla_W \\mathcal{L}\\).",
                    "pitfall": "Backpropagation only computes gradients efficiently—it is not the optimizer itself. Optimizers like SGD or AdamW decide how those gradients update the weights.",
                    "source": "AIE1903 Lecture 2 — Forward Pass, Loss Functions & Backpropagation",
                },
                "questions": [
                    {
                        "id": "l2-n1-q1",
                        "prompt": "What exact role does Backpropagation perform during deep neural network training?",
                        "options": [
                            "It synthesizes raw training datasets from scratch",
                            "It applies the chain rule from output to input to efficiently compute gradients of the loss with respect to all parameters",
                            "It copies test labels directly into model weights",
                            "It randomly drops neurons at inference time",
                        ],
                        "correct": 1,
                        "hint": "Its mathematical backbone is dynamic reuse of derivatives via the chain rule.",
                        "explanation": "Backpropagation reuses upstream partial derivatives via the chain rule to compute gradients for every learnable weight in one backward pass.",
                    },
                    {
                        "id": "l2-n1-q2",
                        "prompt": "If all nonlinear activation functions are removed from a 10-layer MLP leaving only matrix multiplications \\(W^{(l)} x\\), its expressive power collapses to:",
                        "options": [
                            "An arbitrarily complex universal function approximator",
                            "A single linear transformation, since a product of matrices is still one linear matrix",
                            "A 2D convolutional network",
                            "A reinforcement learning policy tree",
                        ],
                        "correct": 1,
                        "hint": "What kind of operator is \\(W_{10} W_9 \\cdots W_1\\)?",
                        "explanation": "Composing linear maps yields another linear map; without nonlinear activations, depth adds zero nonlinear decision boundary capacity.",
                    },
                ],
            },
            "l2-n2": {
                "name": "Activation Beacon",
                "topic": "ReLU & GELU Activations",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Activation functions are nonlinear valves: without them a network draws only straight lines. ReLU is a crisp one-way valve clipping negatives to zero, while GELU is a smooth probabilistic valve favored in modern Transformers.",
                    "core": "ReLU \\(\\max(0,x)\\) has derivative 1 for \\(x>0\\), curing Sigmoid saturation, though permanently negative units suffer 'Dying ReLU'. GELU \\(x\\Phi(x)\\) weights inputs by the Gaussian CDF, remaining smooth around 0 with small negative gradients—standard in BERT, GPT, and ViT.",
                    "example": "Transformer FFN blocks use GELU or SwiGLU (LLaMA/Qwen), converging faster and more smoothly at depth than legacy Sigmoid layers.",
                    "pitfall": "Sigmoid is rarely used in deep hidden layers due to vanishing gradients, yet remains essential at binary classification outputs and gating units mapping values into \\((0,1)\\).",
                    "source": "AIE1903 Lecture 2 — Activation Functions & Gradient Dynamics",
                },
                "questions": [
                    {
                        "id": "l2-n2-q1",
                        "prompt": "Why is Sigmoid rarely used as the hidden-layer activation in deep neural networks?",
                        "options": [
                            "Because Sigmoid outputs exceed 1000",
                            "Because Sigmoid saturates for large |x| with a maximum derivative of only 0.25, causing severe vanishing gradients across layers",
                            "Because Sigmoid is not differentiable anywhere",
                            "Because Sigmoid works only on RGB pixel integers",
                        ],
                        "correct": 1,
                        "hint": "Multiply factors <= 0.25 across 30 layers—what happens to the gradient?",
                        "explanation": "Sigmoid's derivative peaks at 0.25 and approaches 0 in both tails, causing gradients to decay exponentially in deep chains.",
                    },
                    {
                        "id": "l2-n2-q2",
                        "prompt": "Compared with standard ReLU, what distinguishes the GELU activation widely used in Transformers?",
                        "options": [
                            "It is non-differentiable everywhere and outputs integers only",
                            "It is smooth around zero and gates inputs probabilistically, avoiding hard corner kinks and mitigating Dying ReLU",
                            "It zeroes out all positive numbers",
                            "It removes all weights from feed-forward layers",
                        ],
                        "correct": 1,
                        "hint": "Compare ReLU's sharp kink and flat zero negative half-line with GELU's smooth curve.",
                        "explanation": "GELU \\(x\\Phi(x)\\) provides smooth curvature and slight negative gradient flow, improving optimization stability in deep Transformers.",
                    },
                ],
            },
            "l2-n3": {
                "name": "Kernel Mine",
                "topic": "CNN Receptive Fields & Weight Sharing",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Connecting every pixel of a high-res photo to every hidden neuron explodes parameter counts. A CNN slides a compact 'magnifying glass' (kernel) across the image, reusing the exact same edge detector everywhere.",
                    "core": "CNNs bake in two spatial inductive biases: Local Connectivity (each unit reads a small \\(K\\times K\\) patch) and Weight Sharing (the same filter slides across all spatial positions), cutting parameters dramatically while granting translation equivariance.",
                    "example": "A \\(3\\times 3\\) RGB filter uses just \\(3\\times 3\\times 3 + 1 = 28\\) parameters to scan an entire \\(224\\times 224\\) image; stacking layers expands the effective receptive field to global objects.",
                    "pitfall": "A conv layer's parameter count \\(K\\times K\\times C_{in}\\times C_{out}\\) does NOT depend on image height/width \\(H\\times W\\), though activation memory and FLOPs still scale with \\(H\\times W\\).",
                    "source": "AIE1903 Lecture 2 — Convolutions, Receptive Fields & Equivariance",
                },
                "questions": [
                    {
                        "id": "l2-n3-q1",
                        "prompt": "Which two architectural principles let CNNs extract image features with far fewer parameters than fully connected MLPs?",
                        "options": [
                            "Random pixel deletion and bias removal",
                            "Local receptive fields (local connectivity) and kernel weight sharing",
                            "Converting color images into 1D ASCII strings",
                            "Removing all nonlinear activations",
                        ],
                        "correct": 1,
                        "hint": "Think about the size of the sliding window and whether its weights change across positions.",
                        "explanation": "Local receptive fields restrict spatial fan-in while weight sharing reuses each filter across the entire image plane.",
                    },
                    {
                        "id": "l2-n3-q2",
                        "prompt": "If input image resolution increases from \\(224\\times 224\\) to \\(448\\times 448\\), how does the trainable parameter count of a fixed \\(3\\times 3\\) Conv2d layer (3->64 channels) change?",
                        "options": [
                            "It quadruples (4x)",
                            "It doubles (2x)",
                            "It remains completely unchanged (depending only on kernel size and input/output channels)",
                            "It shrinks by half",
                        ],
                        "correct": 2,
                        "hint": "Does the parameter formula K * K * C_in * C_out (+ C_out) contain H or W?",
                        "explanation": "Weight sharing reuses the exact same kernels across spatial locations, so parameter count is independent of \\(H\\times W\\) (only FLOPs increase).",
                    },
                ],
            },
            "l2-n4": {
                "name": "Residual Range",
                "topic": "Residual Skip Connections",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "Rewriting a massive blueprint from scratch invites errors; writing a small diff patch on top of the original is much easier. Residual blocks let each layer learn only the delta \\(F(x)\\) while forwarding \\(x\\) intact along an express highway.",
                    "core": "A residual block computes \\(y = F(x; W) + x\\). Its backward gradient \\(\\frac{\\partial \\mathcal{L}}{\\partial x} = \\frac{\\partial \\mathcal{L}}{\\partial y}\\left(1 + \\frac{\\partial F}{\\partial x}\\right)\\) contains an additive '+1' identity term that carries gradients cleanly across hundreds of ResNet or Transformer layers.",
                    "example": "Every Transformer sublayer wraps attention and FFN inside residual highways: \\(x' = x + \\text{Attn}(\\text{LN}(x))\\).",
                    "pitfall": "When a plain 56-layer net has higher training error than a 20-layer net, that 'Degradation' is an optimization failure—not overfitting—because overfitting lowers training error while raising test error.",
                    "source": "AIE1903 Lecture 2 — ResNet & Residual Gradient Highways",
                },
                "questions": [
                    {
                        "id": "l2-n4-q1",
                        "prompt": "In a residual block \\(y = F(x) + x\\), why is the additive '+1' term in \\(\\frac{\\partial y}{\\partial x} = 1 + \\frac{\\partial F}{\\partial x}\\) so pivotal?",
                        "options": [
                            "It forces all activations to exceed 1",
                            "It creates an unimpeded gradient highway that bypasses multiplicative weight decay, preventing vanishing gradients",
                            "It locks all weights to zero",
                            "It halves the channel dimension",
                        ],
                        "correct": 1,
                        "hint": "Even if ∂F/∂x shrinks near zero, 1 + ∂F/∂x stays near 1.",
                        "explanation": "The identity term transmits upstream gradients directly to earlier layers without attenuation, enabling ultra-deep training.",
                    },
                    {
                        "id": "l2-n4-q2",
                        "prompt": "In the ResNet paper, a plain 56-layer network without skip connections showed higher TRAINING error than a 20-layer network. What does this diagnose?",
                        "options": [
                            "Severe overfitting on the training set",
                            "Optimization degradation—deep plain stacks struggle to learn identity mappings",
                            "Corrupted training labels",
                            "Too few test images",
                        ],
                        "correct": 1,
                        "hint": "Overfitting produces very LOW training error; here even training error got worse!",
                        "explanation": "Higher training error signals optimization degradation, which skip connections cure by making identity mapping the zero-residual default.",
                    },
                ],
            },
            "l2-n5": {
                "name": "Norm Stabilizer",
                "topic": "LayerNorm vs. BatchNorm",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "BatchNorm standardizes each exam subject across the whole classroom of students; LayerNorm standardizes all feature channels inside one individual student's token, working identically even with a batch size of 1.",
                    "core": "BatchNorm computes mean/variance across the batch dimension (sensitive to small batches and variable sequence padding). LayerNorm and RMSNorm normalize across the hidden feature dimension \\(d\\) per individual token, making them independent of batch size and standard in Transformers.",
                    "example": "Modern LLMs (LLaMA, Qwen) apply Pre-LN with RMSNorm before each Attention and FFN block, stabilizing deep gradients without mean-centering overhead.",
                    "pitfall": "Variable-length NLP padding and micro-batches during LLM fine-tuning destabilize BatchNorm statistics—explaining why Transformers universally adopt LayerNorm/RMSNorm.",
                    "source": "AIE1903 Lectures 2 & 3 — Normalization & Pre-LN Transformers",
                },
                "questions": [
                    {
                        "id": "l2-n5-q1",
                        "prompt": "Why do Transformers and LLMs use LayerNorm (or RMSNorm) instead of BatchNorm?",
                        "options": [
                            "LayerNorm normalizes across each single token's feature dimension independently of batch size, naturally handling variable-length sequences and autoregressive decoding",
                            "BatchNorm cannot execute on GPUs",
                            "LayerNorm avoids division operations altogether",
                            "BatchNorm works only on 1D scalars",
                        ],
                        "correct": 0,
                        "hint": "Think about variable-length text batches and single-stream autoregressive inference.",
                        "explanation": "Per-token feature normalization behaves identically in training and single-sample decoding without batch-statistic jitter.",
                    },
                    {
                        "id": "l2-n5-q2",
                        "prompt": "How does RMSNorm simplify traditional LayerNorm in modern large language models?",
                        "options": [
                            "It deletes the learnable scale vector gamma",
                            "It omits mean subtraction (re-centering) and scales solely by the root mean square, speeding up memory-bound ops while preserving stability",
                            "It reverts to normalizing across the batch axis",
                            "It moves normalization after the loss function",
                        ],
                        "correct": 1,
                        "hint": "Compare Root Mean Square against full mean-and-variance standardization.",
                        "explanation": "RMSNorm drops mean calculation and centering, normalizing directly by root-mean-square activation magnitude for faster throughput.",
                    },
                ],
            },
            "l2-n6": {
                "name": "Generalization Keep",
                "topic": "Dropout & Regularization",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "If one star student does every group assignment, the team fails when that student is absent. Dropout randomly benches neurons during training so the network learns distributed, resilient representations, then fields the full squad at test time.",
                    "core": "Overfitting shows low training loss paired with rising validation loss (high variance). Remedies include Weight Decay (L2 penalty), Inverted Dropout (zeroing activations with probability \\(p\\) and scaling by \\(1/(1-p)\\) during training, disabled at inference), data augmentation, and Early Stopping.",
                    "example": "In PyTorch, `model.eval()` disables Dropout and freezes BatchNorm running stats; forgetting `model.eval()` causes noisy, degraded validation metrics.",
                    "pitfall": "Dropout must be turned OFF during standard evaluation/inference so predictions remain deterministic and preserve expected activation scale.",
                    "source": "AIE1903 Lecture 2 — Generalization, Regularization & Train/Eval Modes",
                },
                "questions": [
                    {
                        "id": "l2-n6-q1",
                        "prompt": "In standard Inverted Dropout, how do training and evaluation/inference modes differ?",
                        "options": [
                            "Dropout is off during training and turned on at test time for randomness",
                            "Training randomly masks units with probability p and scales survivors by 1/(1-p); inference disables Dropout so all units participate deterministically",
                            "Both training and inference permanently delete masked weights",
                            "Dropout masks only ground-truth target labels",
                        ],
                        "correct": 1,
                        "hint": "Recall what toggling `model.train()` vs. `model.eval()` changes in PyTorch.",
                        "explanation": "Inverted Dropout scales active units during training so full-network inference needs no rescaling and stays deterministic.",
                    },
                    {
                        "id": "l2-n6-q2",
                        "prompt": "During training, training loss approaches 0 while validation loss steadily rises after epoch 15. What is happening and what is an appropriate fix?",
                        "options": [
                            "Underfitting; delete most of the training set",
                            "Overfitting; apply Early Stopping, stronger Weight Decay / Dropout, or richer training data",
                            "Exploding gradients; multiply the learning rate by 100",
                            "Data leakage; delete the validation split",
                        ],
                        "correct": 1,
                        "hint": "Memorizing the training set while failing unseen validation examples is the textbook signature of what?",
                        "explanation": "Diverging validation loss against near-zero training loss diagnoses overfitting, addressed via early stopping, regularization, and data diversity.",
                    },
                ],
            },
        },
    },
    "ch-3": {
        "name": "L3 Transformer Mechanics",
        "subtitle": "QKV Intuition, Scaled Dot-Product, Multi-Head, Causal Masking & KV Cache",
        "discipline": "Core Transformer Architecture",
        "nodes": {
            "l3-n1": {
                "name": "Query Beacon",
                "topic": "Query-Key-Value Intuition",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Think of self-attention as searching a library: your information need is the Query, each book spine label is a Key, and the pages inside are the Value. Matching Query against all Keys produces weights used to blend the Values.",
                    "core": "Self-attention projects sequence \\(X \\in \\mathbb{R}^{L\\times d}\\) via learnable matrices \\(Q=XW_Q\\), \\(K=XW_K\\), \\(V=XW_V\\). Every token queries all positions and exposes its own Key/Value, connecting arbitrary token distances in \\(O(1)\\) path hops.",
                    "example": "In 'The animal didn't cross the street because it was tired', 'it' produces a Query matching 'animal' much more strongly than 'street', resolving coreference.",
                    "pitfall": "In Self-Attention, Q, K, and V all come from the SAME sequence \\(X\\); only in Cross-Attention does Q come from the decoder while K and V come from another encoder.",
                    "source": "AIE1903 Lecture 3 — Attention Is All You Need Intuition",
                },
                "questions": [
                    {
                        "id": "l3-n1-q1",
                        "prompt": "Within Query-Key-Value attention, which vectors are weighted and summed to form the output contextual representation?",
                        "options": [
                            "Query vectors",
                            "Key vectors",
                            "Value vectors",
                            "Raw vocabulary integer IDs",
                        ],
                        "correct": 2,
                        "hint": "Q and K compute the alignment scores—what do those softmax weights multiply?",
                        "explanation": "Query-Key dot products pass through softmax to weight and sum the Value vectors.",
                    },
                    {
                        "id": "l3-n1-q2",
                        "prompt": "Compared with step-by-step RNN hidden states, what structural advantage lets Self-Attention capture long-range dependencies cleanly?",
                        "options": [
                            "Every pair of positions interacts in an \\(O(1)\\) direct path while the entire sequence trains in parallel",
                            "It requires zero matrix multiplications",
                            "Longer sequences consume less memory",
                            "It attends only to the immediately preceding word",
                        ],
                        "correct": 0,
                        "hint": "How many sequential hops separate token 1 and token 100 in an RNN versus Self-Attention?",
                        "explanation": "Direct all-pairs interactions reduce path length between distant tokens to 1 and unlock full sequence parallelism during training.",
                    },
                ],
            },
            "l3-n2": {
                "name": "Scaling Beacon",
                "topic": "Scaled Dot-Product Attention",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "High-dimensional dot products grow large in magnitude, pushing softmax into an all-or-nothing cliff (0.9999 vs. 0) where gradients freeze. Dividing by \\(\\sqrt{d_k}\\) cools the logits so attention stays trainable.",
                    "core": "Scaled Dot-Product Attention computes \\(\\text{Attention}(Q,K,V)=\\text{softmax}\\left(\\frac{QK^\\top}{\\sqrt{d_k}}\\right)V\\). For zero-mean unit-variance \\(q,k\\), \\(\\text{Var}(q\\cdot k)=d_k\\); dividing by \\(\\sqrt{d_k}\\) restores variance 1 and prevents softmax saturation.",
                    "example": "With head dimension \\(d_k=64\\), logits divide by \\(\\sqrt{64}=8\\); row-wise softmax turns the \\(L\\times L\\) score matrix into probability rows that multiply \\(V \\in \\mathbb{R}^{L\\times d_v}\\).",
                    "pitfall": "Softmax is applied row-wise across Keys (so each Query's weights sum to 1), never globally across the entire \\(L\\times L\\) matrix.",
                    "source": "AIE1903 Lecture 3 — Scaled Dot-Product Derivation",
                },
                "questions": [
                    {
                        "id": "l3-n2-q1",
                        "prompt": "In \\(\\text{Attention}(Q,K,V)=\\text{softmax}\\left(\\frac{QK^\\top}{\\sqrt{d_k}}\\right)V\\) with \\(d_k=64\\), what is \\(\\sqrt{d_k}\\) and why is it needed?",
                        "options": [
                            "64, to make the matrix square",
                            "8, to stabilize dot-product variance and prevent softmax saturation / vanishing gradients",
                            "32, to mask out future tokens",
                            "1, serving only as a notation convention",
                        ],
                        "correct": 1,
                        "hint": "Compute sqrt(64) and recall what large logits do to softmax gradients.",
                        "explanation": "\\(\\sqrt{64}=8\\) normalizes logit variance back to ~1 so softmax retains healthy gradients.",
                    },
                    {
                        "id": "l3-n2-q2",
                        "prompt": "For sequence length \\(L=12\\) and \\(Q, K, V \\in \\mathbb{R}^{12\\times 64}\\), what are the matrix shapes of \\(QK^\\top\\) and the final attention output?",
                        "options": [
                            "\\(64\\times 64\\) and \\(64\\times 12\\)",
                            "\\(12\\times 12\\) and \\(12\\times 64\\)",
                            "\\(12\\times 64\\) and \\(12\\times 12\\)",
                            "\\(12\\times 1\\) and \\(1\\times 64\\)",
                        ],
                        "correct": 1,
                        "hint": "Multiply (12x64) by (64x12), then multiply that result by V (12x64).",
                        "explanation": "\\(QK^\\top\\) forms the \\(12\\times 12\\) token-pair score matrix, and multiplying by \\(V (12\\times 64)\\) outputs \\(12\\times 64\\).",
                    },
                ],
            },
            "l3-n3": {
                "name": "Multi-Head Mine",
                "topic": "Multi-Head Parallel Attention",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "One reviewer reading an essay might focus only on grammar and miss tone. Multi-Head Attention dispatches \\(h\\) specialist reviewers in parallel—tracking syntax, coreference, and discourse at once—before merging their notes.",
                    "core": "Multi-Head Attention splits \\(d_{model}\\) into \\(h\\) subspaces of size \\(d_k = d_{model}/h\\), computes \\(\\text{head}_i = \\text{Attention}(QW_i^Q, KW_i^K, VW_i^V)\\) in parallel, concatenates them, and projects via \\(W^O\\).",
                    "example": "With \\(d_{model}=512\\) and \\(h=8\\), each head operates in 64 dimensions; total FLOPs match a single 512-D head while capturing diverse linguistic relations.",
                    "pitfall": "Using 8 heads does NOT multiply compute by 8x—because each head shrinks hidden width to \\(d_{model}/h\\), keeping total compute comparable to single-head attention.",
                    "source": "AIE1903 Lecture 3 — Multi-Head Subspaces & GQA",
                },
                "questions": [
                    {
                        "id": "l3-n3-q1",
                        "prompt": "With total width \\(d_{model}\\) fixed, what is the primary motivation for splitting attention into \\(h\\) parallel heads?",
                        "options": [
                            "To let the model jointly attend to distinct syntactic and semantic relationships across multiple representation subspaces",
                            "To multiply total parameter count by h",
                            "To eliminate residual connections and LayerNorm",
                            "To assign one human language per head",
                        ],
                        "correct": 0,
                        "hint": "A single attention distribution averages competing patterns; multiple subspaces let heads specialize.",
                        "explanation": "Parallel subspaces capture diverse dependencies simultaneously (e.g., local syntax vs. long-range coreference) before fusing via \\(W^O\\).",
                    },
                    {
                        "id": "l3-n3-q2",
                        "prompt": "If a Transformer layer has \\(d_{model}=768\\) and \\(h=12\\) attention heads, what is each head's dimension \\(d_k\\)?",
                        "options": [
                            "768",
                            "64",
                            "12",
                            "9216",
                        ],
                        "correct": 1,
                        "hint": "Compute d_k = d_model / h.",
                        "explanation": "Splitting 768 evenly across 12 heads gives \\(d_k = 768 / 12 = 64\\).",
                    },
                ],
            },
            "l3-n4": {
                "name": "Causal Range",
                "topic": "Causal Masking & Autoregression",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "When writing word 5 of an essay, you cannot peek at word 6 from an answer key. Causal masking drapes a one-way curtain of \\(-\\infty\\) over the upper-right triangle of attention scores so future weights become strictly zero after softmax.",
                    "core": "Autoregressive modeling \\(\\prod_{t=1}^L P(x_t \\mid x_{<t})\\) trains all positions in parallel via Teacher Forcing while adding \\(-\\infty\\) to scores where \\(j > i\\) BEFORE softmax, ensuring \\(e^{-\\infty}=0\\) and preventing future leakage.",
                    "example": "While training on a 6-token sentence, token 2 attends only to tokens 1..2, yet all 6 next-token losses compute in a single parallel matrix pass.",
                    "pitfall": "Never mask future logits with `0` before softmax (since \\(e^0=1\\) still leaks positive weight!), and never zero out weights AFTER softmax (which breaks row normalization).",
                    "source": "AIE1903 Lecture 3 — Causal Masking & Parallel Teacher Forcing",
                },
                "questions": [
                    {
                        "id": "l3-n4-q1",
                        "prompt": "In causal decoder self-attention, what is the mathematically correct way to block future positions (\\(j > i\\))?",
                        "options": [
                            "Set future attention logits to 0 before softmax",
                            "Add \\(-\\infty\\) to future logits before softmax so their post-softmax weights become strictly 0 while valid weights sum to 1",
                            "Zero out the entire token embedding matrix",
                            "Apply masking only at test time while letting training peek at full sequences",
                        ],
                        "correct": 1,
                        "hint": "Compare exp(0) = 1 against exp(-infinity) = 0.",
                        "explanation": "Adding \\(-\\infty\\) before softmax forces future probabilities to 0 while properly normalizing causal prefix probabilities to sum to 1.",
                    },
                    {
                        "id": "l3-n4-q2",
                        "prompt": "What happens if you train an autoregressive language model WITHOUT a causal mask?",
                        "options": [
                            "Training loss refuses to decrease",
                            "Severe label leakage occurs—the model trivially copies the next ground-truth token during training and collapses during real generation",
                            "GPU memory usage drops by 50%",
                            "The model automatically becomes an image classifier",
                        ],
                        "correct": 1,
                        "hint": "If a student memorizes 'look one column right on the answer sheet', what happens when the sheet is removed?",
                        "explanation": "Without causal masking, tokens attend directly to future targets, yielding artificially near-zero training loss and broken autoregressive inference.",
                    },
                ],
            },
            "l3-n5": {
                "name": "Codec Range",
                "topic": "Encoder vs. Decoder Architectures",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Encoder-only models (BERT) read sentences bidirectionally like a fill-in-the-blank detective—ideal for embeddings and reranking. Decoder-only models (GPT, LLaMA) write left-to-right via next-token prediction, unifying modern general-purpose LLMs.",
                    "core": "Transformers span three families: (1) Encoder-only (bidirectional attention, BERT/BGE—excels at embeddings, classification, reranking); (2) Decoder-only (causal attention, GPT/LLaMA/Qwen—scales cleanly for generation & reasoning); (3) Encoder-Decoder (T5/original translation).",
                    "example": "Production RAG pipelines typically pair an Encoder-only model (BGE/E5) to embed & rerank passages with a Decoder-only LLM to synthesize grounded answers.",
                    "pitfall": "Decoder-only models use a single training objective. Each position contributes a next-token prediction, and the same format supports examples supplied in the prompt.",
                    "source": "AIE1903 Lecture 3 — BERT, T5 & GPT Architectural Trade-offs",
                },
                "questions": [
                    {
                        "id": "l3-n5-q1",
                        "prompt": "What is the core difference in attention visibility between BERT (Encoder-only) and GPT (Decoder-only)?",
                        "options": [
                            "BERT uses bidirectional self-attention (seeing both left and right context), whereas GPT uses causal unidirectional attention (seeing left history only)",
                            "BERT reads right-context only while GPT reads middle tokens only",
                            "BERT lacks attention whereas GPT lacks positional encoding",
                            "Their attention masks are identical and only vocabulary sizes differ",
                        ],
                        "correct": 0,
                        "hint": "Contrast Masked Language Modeling (fill-in-the-blank) with Causal Language Modeling (next-token continuation).",
                        "explanation": "Bidirectional visibility lets encoders build rich holistic representations, while causal masking preserves valid left-to-right generation.",
                    },
                    {
                        "id": "l3-n5-q2",
                        "prompt": "In modern RAG architectures that combine Encoder-only and Decoder-only models, how are responsibilities typically divided?",
                        "options": [
                            "Encoders turn text into dense embeddings and rerank candidates; Decoders synthesize fluent answers grounded in retrieved passages",
                            "Decoders rasterize PDFs while Encoders draw images",
                            "They are mutually exclusive and cannot coexist in one system",
                            "Encoders compute cosine division only without reading text",
                        ],
                        "correct": 0,
                        "hint": "Match bidirectional representation strength vs. autoregressive generation strength.",
                        "explanation": "Bidirectional encoders excel at semantic indexing/reranking while causal decoders excel at grounded answer synthesis.",
                    },
                ],
            },
            "l3-n6": {
                "name": "KV Cache Keep",
                "topic": "KV Cache & Inference Scaling",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "During token-by-token generation, the Keys and Values of the first 1,000 tokens never change. Storing them in a GPU scratchpad (KV Cache) lets each new token compute just one fresh \\(q_t, k_t, v_t\\) instead of re-encoding the whole prefix.",
                    "core": "LLM serving splits into (1) Prefill (compute-bound parallel pass over the prompt, setting TTFT) and (2) Decode (memory-bandwidth-bound step computing \\(q_t\\) against cached \\(K_{1..t}, V_{1..t}\\), cutting step FLOPs from \\(O(L^2)\\) to \\(O(L)\\)). GQA and PagedAttention tame KV-cache VRAM growth.",
                    "example": "LLaMA-3 and Qwen2 share each KV head across groups of Query heads (Grouped-Query Attention), slashing KV Cache footprint by 4x–8x with minimal quality loss.",
                    "pitfall": "KV Cache stores ONLY past Keys and Values—never past Queries—because step \\(t\\) needs only the newest \\(q_t\\) to query all historical \\(K_{1..t}, V_{1..t}\\).",
                    "source": "AIE1903 Lecture 3 — LLM Serving: Prefill, Decode, KV Cache & GQA",
                },
                "questions": [
                    {
                        "id": "l3-n6-q1",
                        "prompt": "During autoregressive decoding, why do engines cache historical Keys and Values (KV Cache) without caching historical Queries?",
                        "options": [
                            "Because Query matrices are identically zero",
                            "Because generating token t only requires the current \\(q_t\\) to attend over \\(K_{1..t}, V_{1..t}\\); earlier Queries are never reused",
                            "Because Queries consume 100x more memory than Keys",
                            "Because past Queries mutate randomly at every step",
                        ],
                        "correct": 1,
                        "hint": "Under causal masking, outputs 1..t-1 are already finalized—whose representation is computed at step t?",
                        "explanation": "Step \\(t\\) computes attention solely for the latest position using \\(q_t\\) against cached prefix Keys and Values.",
                    },
                    {
                        "id": "l3-n6-q2",
                        "prompt": "What deployment bottleneck does Grouped-Query Attention (GQA) directly relieve compared with standard Multi-Head Attention?",
                        "options": [
                            "It sharply reduces KV Cache VRAM footprint and decode memory-bandwidth pressure while preserving near-MHA accuracy",
                            "It expands vocabulary size by 10x",
                            "It skips the Prefill stage completely",
                            "It removes the need for positional encodings",
                        ],
                        "correct": 0,
                        "hint": "If 32 Query heads share 8 KV groups, what happens to KV Cache size?",
                        "explanation": "Sharing K/V heads across Query groups shrinks KV Cache size and HBM bandwidth transfers proportionally during decoding.",
                    },
                ],
            },
        },
    },
}

BUILTIN_CHAPTERS_EN.update({
    "ch-4": {
        "name": "L4 Multimodal Alignment (CLIP)",
        "subtitle": "Dual-Tower Encoders, InfoNCE Loss, ViT Patches, Joint Space & Zero-Shot",
        "discipline": "Multimodal Contrastive Learning",
        "nodes": {
            "l4-n1": {
                "name": "Dual-Tower Beacon",
                "topic": "Dual-Tower Encoder Architecture",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Images are pixel grids while text is discrete symbols. CLIP builds two separate translation towers (Image Encoder + Text Encoder) that project photos and captions onto the same unit sphere, comparing them with one fast dot product.",
                    "core": "CLIP decouples vision (ViT/ResNet -> \\(I_i \\in \\mathbb{R}^d\\)) and text (Transformer -> \\(T_j \\in \\mathbb{R}^d\\)), projecting and L2-normalizing both into a shared hypersphere. Decoupling lets systems pre-index millions of images offline for millisecond text-to-image retrieval.",
                    "example": "Searching 'shiba inu at sunset' across 10M photos requires encoding the text query once and running an inner-product ANN lookup against cached image embeddings.",
                    "pitfall": "Because dual towers interact only at the top via global vectors without token-by-patch cross-attention, they trail deep fusion VLMs on fine spatial counting and compositional reasoning.",
                    "source": "AIE1903 Lecture 4 — CLIP Dual-Encoder Design & Retrieval Efficiency",
                },
                "questions": [
                    {
                        "id": "l4-n1-q1",
                        "prompt": "In large-scale text-to-image search, what is the biggest systems advantage of CLIP's decoupled Dual-Tower architecture?",
                        "options": [
                            "All gallery images can be encoded and indexed offline, so live queries only run the text encoder once plus fast vector search",
                            "Images and text share identical 2D pixel convolution kernels",
                            "No projection or dimension alignment is needed",
                            "Every query concatenates the prompt with all million images inside one giant Transformer",
                        ],
                        "correct": 0,
                        "hint": "If the image tower does not depend on the user's text query, what can be precomputed ahead of time?",
                        "explanation": "Decoupled encoders allow offline pre-indexing of massive image collections and sub-millisecond online query matching.",
                    },
                    {
                        "id": "l4-n1-q2",
                        "prompt": "Compared with early cross-attention fusion architectures, what is the main limitation of a pure Dual-Tower model?",
                        "options": [
                            "It cannot compute cosine similarity",
                            "Modalities interact only through a single top-level dot product, lacking fine-grained region-to-word cross-attention",
                            "It cannot perform any retrieval tasks",
                            "It cannot use Vision Transformers as image encoders",
                        ],
                        "correct": 1,
                        "hint": "Compressing an entire image and sentence into one vector each loses what kind of granular interaction?",
                        "explanation": "Single-vector bottleneck interaction limits fine attribute binding, exact object counting, and multi-step spatial reasoning.",
                    },
                ],
            },
            "l4-n2": {
                "name": "InfoNCE Beacon",
                "topic": "Symmetric InfoNCE Contrastive Loss",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "Predicting exact word-for-word web captions for 400M noisy photos is brittle. Instead, CLIP turns a batch of \\(N\\) image-caption pairs into a matching game—pulling the \\(N\\) true pairs together while pushing \\(N^2-N\\) mismatches apart.",
                    "core": "Given batch size \\(N\\), CLIP forms scaled cosine logits \\(S_{ij} = \\frac{\\hat{I}_i \\cdot \\hat{T}_j}{\\tau}\\) with learnable temperature \\(\\tau\\), averaging row-wise (image-to-text) and column-wise (text-to-image) cross-entropy \\(\\mathcal{L} = \\frac{1}{2}(\\mathcal{L}_{i\\to t} + \\mathcal{L}_{t\\to i})\\).",
                    "example": "CLIP trained with a huge batch size of 32,768 so every positive pair contrasts against 32,767 in-batch negatives per step.",
                    "pitfall": "Smaller temperature \\(\\tau\\) sharpens softmax penalties on hard negatives, but unbounded \\(1/\\tau\\) causes numerical instability—CLIP clamps logit scale to a maximum ceiling.",
                    "source": "AIE1903 Lecture 4 — Contrastive Learning & Symmetric InfoNCE",
                },
                "questions": [
                    {
                        "id": "l4-n2-q1",
                        "prompt": "Why does symmetric InfoNCE contrastive pretraining (as in CLIP) strongly benefit from very large batch sizes (e.g., 32,768)?",
                        "options": [
                            "Large batches supply tens of thousands of diverse in-batch negatives, sharpening decision boundaries in the shared space",
                            "Small batches cannot run matrix multiplication",
                            "Large batches eliminate the text encoder",
                            "InfoNCE mathematically requires batch size to exceed vocabulary size",
                        ],
                        "correct": 0,
                        "hint": "In a batch of size N, how many negative captions compete against each positive caption?",
                        "explanation": "Each item contrasts against \\(N-1\\) in-batch negatives; larger \\(N\\) raises the chance of encountering informative hard negatives.",
                    },
                    {
                        "id": "l4-n2-q2",
                        "prompt": "In CLIP's similarity logits \\(S_{ij} = \\frac{\\hat{I}_i \\cdot \\hat{T}_j}{\\tau}\\), what happens as temperature \\(\\tau\\) becomes smaller?",
                        "options": [
                            "Differences flatten out so all negatives receive identical gradients",
                            "Similarity differences are amplified, sharpening the softmax distribution to penalize hard negatives more heavily",
                            "All similarity scores become identically zero",
                            "The image encoder freezes permanently",
                        ],
                        "correct": 1,
                        "hint": "Dividing logits by a smaller positive number tau makes softmax flatter or peakier?",
                        "explanation": "Smaller \\(\\tau\\) scales logits up, concentrating softmax probability mass and gradient focus onto the hardest competing negatives.",
                    },
                ],
            },
            "l4-n3": {
                "name": "Patch Mine",
                "topic": "ViT Patch Embedding",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Treating every pixel of a \\(224\\times 224\\) image as a token yields 50,176 tokens—crushing quadratic self-attention. Vision Transformer (ViT) slices the image into \\(16\\times 16\\) tiles like a chocolate bar, producing just 196 visual tokens.",
                    "core": "ViT partitions \\(H\\times W\\times C\\) into non-overlapping \\(P\\times P\\) patches (\\(N = HW/P^2\\)), flattens and linearly projects each patch (implemented identically as `Conv2d(kernel_size=P, stride=P)`), adds positional embeddings, and feeds the Transformer.",
                    "example": "For `ViT-B/16` on a \\(224\\times 224\\) image, \\((224/16)\\times(224/16) = 14\\times 14 = 196\\) patch tokens (+1 `[CLS]` token = 197 total).",
                    "pitfall": "Halving patch size \\(P\\) quadruples token count \\(N\\) and multiplies self-attention compute by \\(16\\times\\) (\\(P^{-4}\\) scaling)!",
                    "source": "AIE1903 Lecture 4 — Vision Transformer Patchification & Complexity",
                },
                "questions": [
                    {
                        "id": "l4-n3-q1",
                        "prompt": "When `ViT/16` (patch size \\(16\\times 16\\)) encodes a \\(224\\times 224\\) RGB image, how many visual patch tokens are produced (excluding `[CLS]`)?",
                        "options": [
                            "16",
                            "196 (\\(14\\times 14\\))",
                            "224",
                            "50,176",
                        ],
                        "correct": 1,
                        "hint": "Divide height and width by 16, then multiply rows by columns.",
                        "explanation": "\\(224 / 16 = 14\\) patches per side, giving \\(14 \\times 14 = 196\\) visual patch tokens.",
                    },
                    {
                        "id": "l4-n3-q2",
                        "prompt": "In deep learning frameworks, what single layer implements ViT's non-overlapping \\(P\\times P\\) patch flattening and linear projection cleanly and equivalently?",
                        "options": [
                            "A 2D convolution `Conv2d` with `kernel_size=P` and `stride=P`",
                            "Global Average Pooling over the whole image",
                            "Converting pixel integers to ASCII text for BPE",
                            "Replacing linear projection with BatchNorm",
                        ],
                        "correct": 0,
                        "hint": "When stride equals kernel_size, how do convolution windows tile the image?",
                        "explanation": "`Conv2d(3, d, kernel_size=P, stride=P)` tiles non-overlapping \\(P\\times P\\) blocks and applies the exact same linear projection to each patch.",
                    },
                ],
            },
            "l4-n4": {
                "name": "Joint Space Range",
                "topic": "Cross-Modal Space & Modality Gap",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "Contrastive alignment maps photos and text onto a shared globe so a picture of a 'cat in sunglasses' lands near its caption—yet images and captions still occupy two slightly separated cones on that sphere ('Modality Gap').",
                    "core": "Joint embedding spaces project heterogeneous modalities onto \\(\\mathbb{S}^{d-1}\\). Empirically, image embeddings and text embeddings cluster in distinct sub-cones (Modality Gap), so well-matched pairs can still have modest cosine similarity. The numerical range depends on the encoder and dataset.",
                    "example": "Beyond retrieval, CLIP's aligned space powers text conditioning in diffusion models and serves as the frozen vision backbone in VLMs such as LLaVA.",
                    "pitfall": "Never hardcode a naive 0.85 cosine cutoff on CLIP image-text scores—rank candidates relatively or calibrate thresholds on validation data due to the Modality Gap.",
                    "source": "AIE1903 Lecture 4 — Joint Hypersphere Geometry & Modality Gap",
                },
                "questions": [
                    {
                        "id": "l4-n4-q1",
                        "prompt": "In a CLIP retrieval run, a matching image and caption score 0.31. How can the correct match still score well below 1?",
                        "options": [
                            "Because pretraining failed and weights are random",
                            "Because of the Modality Gap—image and text vectors occupy separate cones on the hypersphere, so relative ranking and calibrated thresholds matter",
                            "Because cosine similarity is mathematically capped at 0.35",
                            "Because image and text vectors have different dimensions",
                        ],
                        "correct": 1,
                        "hint": "Do image embeddings and text embeddings overlap into a single identical cloud on the unit sphere?",
                        "explanation": "The Modality Gap keeps cross-modal absolute cosines moderate (~0.3) even when relative top-K retrieval rankings are highly accurate.",
                    },
                    {
                        "id": "l4-n4-q2",
                        "prompt": "Beyond zero-shot classification and search, what foundational role do pretrained CLIP encoders play across modern generative AI?",
                        "options": [
                            "Serving as text conditioning encoders for diffusion models and frozen vision backbones for multimodal LLMs like LLaVA",
                            "Replacing operating system file allocators",
                            "Performing pure audio waveform denoising only",
                            "Compressing lossless ZIP archives",
                        ],
                        "correct": 0,
                        "hint": "Think about how Stable Diffusion reads prompts and how LLaVA encodes images.",
                        "explanation": "CLIP's semantically aligned visual and textual representations anchor both text-to-image diffusion and vision-language models.",
                    },
                ],
            },
            "l4-n5": {
                "name": "Zero-Shot Range",
                "topic": "Zero-Shot Prompt Classification",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Traditional classifiers lock into fixed output neurons and need retraining for new classes. CLIP turns any class list into natural sentences ('a photo of a {label}') and picks whichever sentence vector aligns closest with the image.",
                    "core": "Zero-shot classification embeds \\(K\\) class names inside prompt templates (`a photo of a {class}.`) via the text tower into prototypes \\(\\{w_1,\\dots,w_K\\}\\), predicting \\(\\arg\\max_k (v \\cdot w_k)\\) for test image vector \\(v\\) with zero task-specific fine-tuning.",
                    "example": "Prompt Ensembling averages embeddings across dozens of templates ('a close-up photo of a {label}', 'a sketch of a {label}'), boosting ImageNet zero-shot accuracy for free.",
                    "pitfall": "Feeding bare single nouns like `boxer` invites polysemy ambiguity (athlete vs. dog breed); domain-aware prompt templates ('a photo of a {label}, a type of pet') disambiguate context.",
                    "source": "AIE1903 Lecture 4 — Zero-Shot Transfer & Prompt Ensembling",
                },
                "questions": [
                    {
                        "id": "l4-n5-q1",
                        "prompt": "How does pretrained CLIP perform zero-shot classification on 50 unseen animal species without training a new classification head?",
                        "options": [
                            "Insert each species name into prompt templates to encode 50 text prototypes, then pick the highest cosine similarity with the image embedding",
                            "Collect 500,000 labeled photos to train a fresh softmax layer",
                            "Randomly assign images among the first 5 labels",
                            "Concatenate raw pixel values onto class strings before BPE",
                        ],
                        "correct": 0,
                        "hint": "CLIP reformulates closed-set classification into what cross-modal operation?",
                        "explanation": "Classification becomes image-to-text prototype retrieval in the shared embedding space, requiring zero gradient updates.",
                    },
                    {
                        "id": "l4-n5-q2",
                        "prompt": "Why does a full template like `a photo of a {label}, a type of pet` outperform passing the bare word `{label}` in CLIP zero-shot classification?",
                        "options": [
                            "It shortens token length",
                            "It matches natural web-caption pretraining distribution and resolves lexical ambiguity (e.g., 'boxer' the dog vs. athlete)",
                            "It skips half of the ViT layers",
                            "It forces cosine similarities to become integers",
                        ],
                        "correct": 1,
                        "hint": "Were CLIP's web captions full descriptive phrases or isolated dictionary nouns?",
                        "explanation": "Full templates bridge the distribution gap to natural captions and supply semantic context to disambiguate polysemous labels.",
                    },
                ],
            },
            "l4-n6": {
                "name": "Boundary Fortress",
                "topic": "CLIP Compositional Blind Spots",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "CLIP is an ace keyword spotter—it instantly sees 'red sphere' and 'blue cube'—yet often stumbles when asked whether it is 'a red sphere left of a blue cube' or 'a blue sphere left of a red cube'.",
                    "core": "CLIP exhibits structural blind spots: (1) Compositional / Bag-of-Words bias (weak attribute-object binding and spatial relation sensitivity); (2) Weak exact counting & dense tiny-text OCR; (3) Inherited web dataset biases.",
                    "example": "On compositional benchmarks like Winoground and ARO, swapping 'horse eating grass' to 'grass eating horse' often yields nearly identical CLIP similarity scores.",
                    "pitfall": "Do not deploy vanilla CLIP alone for dense invoice OCR, exact shelf counting, or multi-step spatial QA—pair dedicated OCR/detectors or generative VLMs (LLaVA, Qwen-VL).",
                    "source": "AIE1903 Lecture 4 — Compositional Failures & Hard-Negative Remedies",
                },
                "questions": [
                    {
                        "id": "l4-n6-q1",
                        "prompt": "Which visual task most directly exposes standard CLIP's compositional 'Bag-of-Words' blind spot?",
                        "options": [
                            "Distinguishing a photo of an elephant from a car",
                            "Distinguishing 'a girl in red standing left of a boy in blue' from 'a girl in blue standing left of a boy in red'",
                            "Retrieving snowy mountain landscapes",
                            "Recognizing common fruit categories",
                        ],
                        "correct": 1,
                        "hint": "Compare coarse object presence against attribute binding and spatial order.",
                        "explanation": "Standard contrastive batches rarely require word-order or attribute-binding precision, leaving global embeddings insensitive to relational swaps.",
                    },
                    {
                        "id": "l4-n6-q2",
                        "prompt": "Why does standard CLIP struggle to learn strict attribute-object binding during pretraining, and what helps fix it?",
                        "options": [
                            "Random in-batch negatives differ in coarse nouns so shortcut features suffice; training with compositional hard negatives (e.g., NegCLIP) or generative VLMs improves binding",
                            "Image encoders cannot detect red vs. blue wavelengths",
                            "Cosine similarity cannot represent negative values",
                            "Setting the learning rate to zero fixes binding automatically",
                        ],
                        "correct": 0,
                        "hint": "If 99% of batch negatives don't even contain both a boy and a girl, does the loss force relational reasoning?",
                        "explanation": "Easy negatives encourage bag-of-nouns shortcuts; hard relational negatives and token-level VLM decoding enforce fine compositional structure.",
                    },
                ],
            },
        },
    },
    "ch-5": {
        "name": "L5 Vision-Language Models (LLaVA)",
        "subtitle": "MLP Projector, Token Fusion, Two-Stage Tuning, Hallucinations & AnyRes",
        "discipline": "Vision-Language Large Models",
        "nodes": {
            "l5-n1": {
                "name": "Projector Beacon",
                "topic": "Vision-Language MLP Projector",
                "archetype": "Concept & Distinction",
                "manual": {
                    "intuition": "CLIP ViT is a sharp eye that cannot chat; an LLM is an articulate brain that cannot see. LLaVA wires a lightweight 2-layer MLP adapter between them, translating visual patch vectors directly into the LLM's word-embedding dialect.",
                    "core": "LLaVA chains three modules: frozen vision encoder \\(g(\\cdot)\\) (CLIP ViT) -> cross-modal projector \\(W(\\cdot)\\) (2-layer GELU MLP in LLaVA-1.5) -> LLM \\(f_\\phi(\\cdot)\\). The projector maps visual patch features \\(Z_v \\in \\mathbb{R}^{N\\times d_v}\\) into LLM embedding dimension \\(H_v \\in \\mathbb{R}^{N\\times d_{\\text{llm}}}\\) .",
                    "example": "Mapping 576 CLIP patches from 1024-D into a 4096-D LLM hidden space takes a compact \\(1024\\to 4096\\to 4096\\) MLP.",
                    "pitfall": "Unlike Q-Former's heavy compression into 32 query tokens, an MLP projector preserves full spatial patch detail and trains fast, at the cost of feeding more visual tokens into the LLM.",
                    "source": "AIE1903 Lecture 5 — LLaVA Architecture & Connector Trade-offs",
                },
                "questions": [
                    {
                        "id": "l5-n1-q1",
                        "prompt": "In the LLaVA architecture, what module bridges the frozen CLIP ViT encoder and the Large Language Model?",
                        "options": [
                            "A JPEG file compression codec",
                            "A cross-modal projector (linear layer or 2-layer MLP) mapping visual patch features into the LLM's token embedding space",
                            "A standalone audio waveform vocoder",
                            "A hand-crafted regex rule table",
                        ],
                        "correct": 1,
                        "hint": "Visual feature width and LLM embedding width differ—what translates between those vector spaces?",
                        "explanation": "LLaVA's linear/MLP projector maps ViT patch embeddings into visual tokens directly consumable by the LLM.",
                    },
                    {
                        "id": "l5-n1-q2",
                        "prompt": "Compared with heavily compressing Q-Former connectors, what is the hallmark trade-off of LLaVA-1.5's 2-layer MLP projector retaining all patch tokens?",
                        "options": [
                            "It preserves fine spatial patch detail with minimal architectural complexity, while increasing visual token count and LLM prefill cost",
                            "It compresses every image to 0 tokens",
                            "Q-Former cannot process images at all",
                            "MLP projectors require zero alignment training",
                        ],
                        "correct": 0,
                        "hint": "Compare keeping all 576 spatial patches vs. squeezing into 32 bottleneck queries.",
                        "explanation": "Retaining every patch preserves fine spatial fidelity and trains cleanly, while lengthening the sequence processed by the LLM.",
                    },
                ],
            },
            "l5-n2": {
                "name": "Fusion Beacon",
                "topic": "Multimodal Sequence Token Fusion",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Once visual patches share the exact vector dimension of word embeddings, the `<image>` placeholder is simply spliced out for visual tokens—forming one unified sequence for standard next-token prediction.",
                    "core": "Early sequence fusion replaces `<image>` with projected visual tokens \\(H_v = [v_1,\\dots,v_M]\\) concatenated alongside system and user text embeddings \\([H_{\\text{sys}}, H_v, H_q]\\). Cross-entropy loss is computed ONLY over assistant response tokens.",
                    "example": "A prompt `<img> Which year grew fastest in this bar chart?` becomes `[576 visual tokens] + [12 text tokens]`, letting every LLM attention head attend freely across text and image patches.",
                    "pitfall": "During SFT loss computation, visual tokens and user prompt tokens MUST be masked (e.g., label `-100`) so gradients train only the assistant's generated answer.",
                    "source": "AIE1903 Lecture 5 — Multimodal Sequence Splicing & Masked Answer Loss",
                },
                "questions": [
                    {
                        "id": "l5-n2-q1",
                        "prompt": "How are visual features fused with user text prompts inside LLaVA-style autoregressive VLMs?",
                        "options": [
                            "Projected visual tokens replace the image placeholder and concatenate directly with text embeddings into one unified Transformer sequence",
                            "Image pixels and word IDs are averaged into a single scalar",
                            "Only the image enters layer 1 while user text is discarded",
                            "External OCR converts the image into plain text and deletes all visual features",
                        ],
                        "correct": 0,
                        "hint": "After the projector, visual tokens have the exact same hidden dimension as what?",
                        "explanation": "Dimension-aligned visual tokens concatenate seamlessly with text tokens so standard causal self-attention fuses both modalities.",
                    },
                    {
                        "id": "l5-n2-q2",
                        "prompt": "During Multimodal Supervised Fine-Tuning (SFT), which tokens in the sequence contribute to the cross-entropy training loss?",
                        "options": [
                            "Visual patch tokens only",
                            "Assistant response tokens only—system prompts, visual tokens, and user questions are masked out",
                            "Only the first word of every sentence",
                            "Raw RGB integer pixel targets",
                        ],
                        "correct": 1,
                        "hint": "Should the assistant learn to answer questions, or waste capacity predicting the user's prompt?",
                        "explanation": "Masking system, image, and user tokens focuses supervision strictly on generating accurate, helpful assistant responses.",
                    },
                ],
            },
            "l5-n3": {
                "name": "Two-Stage Mine",
                "topic": "Two-Stage Visual Instruction Tuning",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Unfreezing the LLM immediately alongside a randomly initialized projector floods the pretrained brain with noisy gradients! LLaVA first freezes both ends to train only the adapter (Stage 1), then unfreezes the LLM on rich visual instructions (Stage 2).",
                    "core": "LLaVA's two-stage recipe: (1) Stage 1 Feature Alignment—freeze ViT and LLM, train ONLY the projector on image-caption pairs; (2) Stage 2 Visual Instruction Tuning—keep ViT frozen, jointly fine-tune projector + LLM (full or LoRA) on multi-turn QA, detailed descriptions, and complex reasoning.",
                    "example": "LLaVA prompted text-only GPT-4 with captions and bounding boxes to synthesize 158K diverse visual instruction-following conversations.",
                    "pitfall": "Skipping Stage 1 alignment risks catastrophic forgetting as random initial projector activations corrupt pretrained LLM weights.",
                    "source": "AIE1903 Lecture 5 — Two-Stage Alignment & Synthetic Instruction Data",
                },
                "questions": [
                    {
                        "id": "l5-n3-q1",
                        "prompt": "During Stage 1 (Feature Alignment) of LLaVA training, which parameters are frozen and which are updated?",
                        "options": [
                            "Both the vision encoder and the LLM are frozen; only the cross-modal projector is trained",
                            "The projector is frozen while a random vision encoder trains from scratch",
                            "Every module is unfrozen with a huge learning rate",
                            "All parameters are frozen with zero gradient updates",
                        ],
                        "correct": 0,
                        "hint": "Protect the pretrained vision and language backbones while warming up the new bridge.",
                        "explanation": "Stage 1 aligns the projector into the LLM's embedding space while shielding pretrained LLM weights from random initial gradients.",
                    },
                    {
                        "id": "l5-n3-q2",
                        "prompt": "What changes in Stage 2 (Visual Instruction Tuning) compared with Stage 1?",
                        "options": [
                            "The LLM is unfrozen (or LoRA-tuned) alongside the projector on multi-turn visual QA, detailed descriptions, and reasoning instructions",
                            "Training reverts to 1000-way ImageNet label classification",
                            "All text tokens are removed for pure pixel reconstruction",
                            "The cross-modal projector is deleted",
                        ],
                        "correct": 0,
                        "hint": "Stage 1 teaches basic caption alignment; Stage 2 teaches conversational instruction following.",
                        "explanation": "Jointly tuning projector and LLM on diverse instruction datasets unlocks multi-turn visual dialogue and reasoning.",
                    },
                ],
            },
            "l5-n4": {
                "name": "Grounding Range",
                "topic": "Visual Hallucinations & Grounding",
                "archetype": "Causality & Diagnosis",
                "manual": {
                    "intuition": "Show a VLM a spotless kitchen counter and ask 'Is there a toaster next to the microwave?' Because text corpora mention kitchens and toasters together constantly, an ungrounded VLM may blurt out 'Yes!'—a classic visual hallucination.",
                    "core": "Visual hallucinations arise from (1) overpowering language co-occurrence priors & sycophancy toward leading prompts, (2) low-res or lossy visual encoding, and (3) lack of negative/abstention SFT examples. Mitigations include balanced negative QA, bounding-box Grounding, Visual Contrastive Decoding, and multimodal DPO.",
                    "example": "The POPE benchmark specifically probes whether VLMs falsely affirm high-co-occurrence objects that are absent from the image.",
                    "pitfall": "Sycophantic VLMs often invent answers to presupposition traps ('What brand is the red car?' when no car exists)—requiring counterfactual refusal data and grounded verification.",
                    "source": "AIE1903 Lecture 5 — Hallucination Causes, POPE & Grounded Alignment",
                },
                "questions": [
                    {
                        "id": "l5-n4-q1",
                        "prompt": "When a VLM claims a toaster is on a kitchen counter despite none being visible in the photo, what is a primary root cause?",
                        "options": [
                            "Strong language co-occurrence priors overriding visual evidence, compounded by scarce negative/refusal examples in SFT",
                            "GPUs cannot render color channels",
                            "The tokenizer lacks the word 'no'",
                            "Projector output dimension is too wide",
                        ],
                        "correct": 0,
                        "hint": "'Kitchen' and 'toaster' co-occur heavily in pretraining text, tempting the LLM to guess from statistical habit.",
                        "explanation": "Language priors and a bias toward affirmative answers can lead a model to name a plausible object even when it is absent from the image.",
                    },
                    {
                        "id": "l5-n4-q2",
                        "prompt": "Which engineering and training intervention systematically reduces visual hallucinations in VLMs?",
                        "options": [
                            "Raising decoding temperature to 2.0",
                            "Incorporating balanced negative/refusal data, spatial Grounding supervision, and factuality-aware multimodal DPO",
                            "Downsampling all images to 64x64 pixels",
                            "Deleting the vision encoder completely",
                        ],
                        "correct": 1,
                        "hint": "Help the model see fine details clearly, say 'not present' when appropriate, and anchor claims to regions.",
                        "explanation": "Counterfactual refusal samples, region grounding, high-res inputs, and preference alignment curb sycophantic fabrication.",
                    },
                ],
            },
            "l5-n5": {
                "name": "AnyRes Range",
                "topic": "Dynamic High-Resolution (AnyRes)",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Squashing a dense A4 financial table into a tiny \\(336\\times 336\\) thumbnail blurs fine print into mush. AnyRes dynamic tiling pairs a zoomed-out global overview thumbnail with crisp high-res local tiles.",
                    "core": "Fixed low-res ViTs struggle on OCR, charts, and UI screens. AnyRes (LLaVA-NeXT) and dynamic-resolution VLMs (Qwen2-VL) split high-res images of arbitrary aspect ratio into sub-image tiles encoded in parallel alongside a downsampled global overview image.",
                    "example": "A \\(672\\times 672\\) document splits into four \\(336\\times 336\\) high-res quadrant tiles + one \\(336\\times 336\\) global overview, dramatically lifting DocVQA and ChartQA accuracy.",
                    "pitfall": "Multi-tile slicing multiplies visual tokens (e.g., 5x576 = 2,880 tokens), so modern VLMs apply 2x2 spatial token merging (Pixel Unshuffle) to cut visual token counts by 4x.",
                    "source": "AIE1903 Lecture 5 — AnyRes Dynamic Tiling & Token Compression",
                },
                "questions": [
                    {
                        "id": "l5-n5-q1",
                        "prompt": "In LLaVA-NeXT's AnyRes tiling scheme, why is a downsampled global thumbnail included alongside the high-resolution local tiles?",
                        "options": [
                            "To make the total token count an odd integer",
                            "Local tiles preserve fine print while the global thumbnail preserves holistic layout and cross-tile spatial context",
                            "Because local tiles cannot pass through ViT",
                            "To replace the user's text prompt",
                        ],
                        "correct": 1,
                        "hint": "If an image is sliced into four quadrants without an overview, cross-boundary layout relationships break.",
                        "explanation": "Combining a global context view with local high-res crops delivers both macro composition and sharp micro OCR detail.",
                    },
                    {
                        "id": "l5-n5-q2",
                        "prompt": "Because high-resolution tiling multiplies visual token counts, how do modern VLMs compress visual sequence length without losing fine detail?",
                        "options": [
                            "Merging adjacent 2x2 spatial patch features (e.g., Pixel Unshuffle / MLP pooling) to cut visual token count to 1/4",
                            "Randomly deleting 90% of input pixels",
                            "Binarizing all images into 1-bit black and white",
                            "Capping assistant answers at 5 words",
                        ],
                        "correct": 0,
                        "hint": "Neighboring 2x2 patches carry high spatial redundancy—packing them into one wider vector shrinks sequence length by 4x.",
                        "explanation": "2x2 spatial token merging preserves local features across channels while slashing LLM prefill and KV-cache overhead by 4x.",
                    },
                ],
            },
            "l5-n6": {
                "name": "VLM Audit Keep",
                "topic": "VLM Benchmarks & Failure Diagnosis",
                "archetype": "Text & Interpretation",
                "manual": {
                    "intuition": "To verify a VLM truly 'sees', run an image-free Blind Test! If hiding the image still scores 80%, check the benchmark for text shortcuts and examples seen during pretraining.",
                    "core": "Stratify VLM evaluation across (1) general perception/reasoning (MMBench, MMMU), (2) dense OCR/charts (DocVQA, ChartQA, OCRBench), (3) hallucination probing (POPE, HallusionBench), and (4) visual dependency audits (comparing with-image vs. blind text-only accuracy, as in MMStar).",
                    "example": "MMStar filters out benchmark items solvable by text-only LLMs without looking at the image, exposing genuine multimodal perception gaps.",
                    "pitfall": "Never pick a production VLM off a single aggregate leaderboard number—audit domain-specific failure modes (table row drift, tiny text OCR, hallucinated footnotes) separately.",
                    "source": "AIE1903 Lecture 5 — VLM Evaluation Suites, Blind Tests & Error Attribution",
                },
                "questions": [
                    {
                        "id": "l5-n6-q1",
                        "prompt": "When auditing a multimodal VLM benchmark, why do researchers run a text-only 'Blind Test' with images removed?",
                        "options": [
                            "To calibrate monitor brightness",
                            "To verify visual dependency and detect items solvable via pure language priors or benchmark memorization without looking at the image",
                            "To reduce GPU training epochs",
                            "Because higher blind scores prove a stronger vision encoder",
                        ],
                        "correct": 1,
                        "hint": "If a student scores 85% on a 'visual' exam blindfolded, what was the exam actually measuring?",
                        "explanation": "High accuracy with the image hidden suggests text shortcuts or possible training-data contamination.",
                    },
                    {
                        "id": "l5-n6-q2",
                        "prompt": "A deployed VLM misreads values across adjacent rows in high-res financial tables and fabricates nonexistent footnotes. What combined remedy best addresses both symptoms?",
                        "options": [
                            "Adopt dynamic high-resolution tiling (AnyRes) for table clarity plus structured document tuning and grounded citation/abstention constraints",
                            "Downsample every financial page to 128x128 pixels",
                            "Shrink the text tokenizer vocabulary",
                            "Disable self-attention layers",
                        ],
                        "correct": 0,
                        "hint": "Map each symptom: row drift = resolution/layout fidelity; fabricated footnotes = hallucination/grounding.",
                        "explanation": "High-res tiling resolves dense table alignment while grounded citation and refusal training suppress fabricated claims.",
                    },
                ],
            },
        },
    },
    "ch-6": {
        "name": "L6 Prompting, RAG & Agents",
        "subtitle": "Chain-of-Thought, Semantic Chunking, Vector/Hybrid Search, Grounding & Agents",
        "discipline": "LLM Engineering & Retrieval Systems",
        "nodes": {
            "l6-n1": {
                "name": "CoT Beacon",
                "topic": "In-Context Learning & Chain-of-Thought",
                "archetype": "Text & Interpretation",
                "manual": {
                    "intuition": "Forcing an LLM to solve a multi-step word problem in a single output token is like doing algebra without scratch paper. Chain-of-Thought (CoT) gives the model scratchpad tokens so each intermediate step feeds attention into the next.",
                    "core": "In-Context Learning steers behavior without weight updates: Zero-Shot specifies clear task schemas; Few-Shot supplies \\(k\\) demonstrations; Chain-of-Thought elicits explicit intermediate reasoning steps, optionally paired with Self-Consistency (majority vote across sampled chains).",
                    "example": "Prompting 'List known variables, derive step by step, then output final JSON' sharply boosts math, logic, and debugging accuracy.",
                    "pitfall": "Long CoT is not universally better: on simple extraction or classification, verbose reasoning inflates latency/cost and can overthink straightforward answers.",
                    "source": "AIE1903 Lecture 6 — Prompt Engineering, ICL, CoT & Self-Consistency",
                },
                "questions": [
                    {
                        "id": "l6-n1-q1",
                        "prompt": "How does Chain-of-Thought (CoT) prompting improve multi-step reasoning accuracy without modifying model weights?",
                        "options": [
                            "It externalizes intermediate reasoning into generated tokens, granting extra autoregressive compute depth and working memory for subsequent steps",
                            "It secretly runs backpropagation in the background",
                            "It restricts outputs to a single digit",
                            "It deletes all feed-forward layers",
                        ],
                        "correct": 0,
                        "hint": "Every intermediate token generated by an autoregressive decoder becomes part of what for the next step?",
                        "explanation": "Generated intermediate steps act as an explicit working-memory scratchpad attended over by later tokens.",
                    },
                    {
                        "id": "l6-n1-q2",
                        "prompt": "How does Self-Consistency build on Chain-of-Thought to further stabilize complex reasoning?",
                        "options": [
                            "Setting temperature to 0 and sampling a single greedy path",
                            "Sampling multiple diverse reasoning paths and taking a majority vote over their final answers",
                            "Randomly deleting half of the user prompt",
                            "Encrypting generated text into hex strings",
                        ],
                        "correct": 1,
                        "hint": "Correct answers tend to converge across multiple valid derivations whereas arithmetic slips scatter.",
                        "explanation": "Aggregating consensus across diverse sampled reasoning chains smooths out single-path stochastic reasoning errors.",
                    },
                ],
            },
            "l6-n2": {
                "name": "Chunking Beacon",
                "topic": "Semantic Chunking & Overlap",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Slicing a textbook rigidly every 500 characters can cleave an equation straight from its variable definitions. Structure-aware chunking cuts along section boundaries and keeps a 10%–20% overlap buffer.",
                    "core": "RAG chunking balances Chunk Size (too small loses context; too large dilutes embeddings with noise) and Chunk Overlap (preserving cross-boundary continuity). Advanced pipelines use heading-aware recursive splitting and Small-to-Big (Parent-Child) retrieval.",
                    "example": "Retrieve precisely against 256-token child chunks, then feed the enclosing 800-token parent section with its document/section title header into the LLM.",
                    "pitfall": "Orphan chunks like 'It uses a dual-tower architecture' lose their referent without metadata headers—prepend `[Doc: Lecture 4 | Section: CLIP]` before embedding!",
                    "source": "AIE1903 Lecture 6 — Document Chunking, Overlap & Parent-Child Retrieval",
                },
                "questions": [
                    {
                        "id": "l6-n2-q1",
                        "prompt": "Why do RAG pipelines configure a 10%–15% sliding overlap between adjacent text chunks?",
                        "options": [
                            "To double disk usage intentionally",
                            "To prevent hard boundaries from severing premises, equations, or coreferences away from their conclusions",
                            "To merge the entire corpus into a single chunk",
                            "To skip vector embedding computation",
                        ],
                        "correct": 1,
                        "hint": "What happens if a formula lands at the end of chunk 1 and its symbol definitions start chunk 2?",
                        "explanation": "Overlap preserves boundary context so concepts spanning split points remain intact in at least one chunk.",
                    },
                    {
                        "id": "l6-n2-q2",
                        "prompt": "How does Small-to-Big (Parent-Child) retrieval resolve the tension between retrieval precision and generation context?",
                        "options": [
                            "It indexes fine-grained child chunks for sharp vector matching, then supplies their broader parent passage to the LLM for complete context",
                            "It retrieves giant chapters and truncates them to 10 characters for the LLM",
                            "It indexes only punctuation marks",
                            "It replaces text chunking with image cropping",
                        ],
                        "correct": 0,
                        "hint": "Decouple the unit used for focused embedding search from the unit passed into the generator.",
                        "explanation": "Focused child chunks yield high-precision similarity hits while parent passages give the LLM full surrounding context.",
                    },
                ],
            },
            "l6-n3": {
                "name": "ANN Vector Mine",
                "topic": "Dense Vector Retrieval & ANN",
                "archetype": "Formula & Theorem",
                "manual": {
                    "intuition": "Brute-force scanning 10M vectors on every user query is too slow. Approximate Nearest Neighbor (ANN) indexes like HNSW build multi-layer expressways across vector space to jump to top neighbors in milliseconds.",
                    "core": "Dense retrieval embeds chunks offline and queries online via ANN structures (HNSW navigable small-world graphs, IVF-PQ inverted quantization), trading a tiny recall epsilon for orders-of-magnitude sublinear speedup.",
                    "example": "A query 'how to stop model fabrication' retrieves passages titled 'Mitigating LLM Hallucinations' despite zero shared surface words.",
                    "pitfall": "Queries and indexed documents MUST come from the exact same embedding model version! Swapping query encoders without re-indexing the corpus produces meaningless random scores.",
                    "source": "AIE1903 Lecture 6 — Dense Retrieval, HNSW & Embedding Space Compatibility",
                },
                "questions": [
                    {
                        "id": "l6-n3-q1",
                        "prompt": "Why do production vector databases use ANN indexes (such as HNSW or IVF) instead of exact brute-force scans?",
                        "options": [
                            "They trade a negligible recall margin to slash multi-million-vector query latency from seconds down to milliseconds",
                            "They guarantee scanning 100% of stored vectors on every query",
                            "They collapse all embeddings to 1D scalars",
                            "They support exact substring matching only",
                        ],
                        "correct": 0,
                        "hint": "What trade-off does 'Approximate Nearest Neighbor' make for massive speed?",
                        "explanation": "Graph and cluster pruning narrow search to a tiny candidate fraction, achieving 95%–99%+ recall at millisecond latency.",
                    },
                    {
                        "id": "l6-n3-q2",
                        "prompt": "A team upgrades their online query embedding model from Model A to Model B without re-embedding the existing document index. What happens?",
                        "options": [
                            "Retrieval accuracy immediately doubles",
                            "Retrieval collapses into near-random noise because independent embedding models have incompatible coordinate spaces",
                            "Latency slows down by 1% with identical results",
                            "The database automatically translates Model A vectors into Model B",
                        ],
                        "correct": 1,
                        "hint": "Are coordinate axes aligned across two independently trained neural embedding models?",
                        "explanation": "Separate embedding models induce unrelated vector geometries; upgrading the encoder requires re-indexing all documents.",
                    },
                ],
            },
            "l6-n4": {
                "name": "Rerank Range",
                "topic": "Hybrid Search & Cross-Encoder Reranking",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "Dense search grasps synonyms but can miss exact error codes (`ERR_504`); BM25 nails exact strings but misses paraphrases. Hybrid Search pools top-50 candidates from both, then a Cross-Encoder Reranker reads each `(query, doc)` pair deeply to pick the best top-5.",
                    "core": "Two-stage RAG funnel: (1) Hybrid Recall merges sparse BM25 + dense ANN via Reciprocal Rank Fusion (\\(\\sum \\frac{1}{k + \\text{rank}_i}\\)); (2) Cross-Encoder Reranking concatenates `(query, chunk)` for full cross-attention scoring to select top-K context.",
                    "example": "Searching 'LLaMA-3 RoPE base theta value' uses BM25 to lock onto `LLaMA-3`/`RoPE`, dense search for rotary frequency prose, and a Cross-Encoder to rank the exact parameter table #1.",
                    "pitfall": "Cross-Encoders cannot precompute document vectors offline because every query interacts token-by-token with every candidate—restricting them to reranking top-50/100 candidates.",
                    "source": "AIE1903 Lecture 6 — BM25 + Dense Hybrid Retrieval, RRF & Reranking",
                },
                "questions": [
                    {
                        "id": "l6-n4-q1",
                        "prompt": "Why do robust RAG systems combine sparse BM25 keyword search with dense vector search (Hybrid Search)?",
                        "options": [
                            "They complement each other: BM25 guarantees exact hits on identifiers, formulas, and rare terms, while dense vectors capture semantic paraphrases",
                            "To eliminate the LLM generator altogether",
                            "To return only sentences containing numbers",
                            "To cut storage space in half",
                        ],
                        "correct": 0,
                        "hint": "Compare searching an exact course code `AIE1903` vs. a conceptual paraphrase.",
                        "explanation": "Lexical precision and semantic recall compensate for each other's blind spots when fused via RRF.",
                    },
                    {
                        "id": "l6-n4-q2",
                        "prompt": "If a Cross-Encoder Reranker is much more accurate than bi-encoder vector search, why isn't it run directly across all 1,000,000 documents?",
                        "options": [
                            "Cross-Encoders must run live full cross-attention on every concatenated (query, document) pair and cannot pre-index document vectors offline",
                            "Cross-Encoders accept at most 50 characters",
                            "Cross-Encoders work on English text only",
                            "Cross-Encoders cannot run on GPUs",
                        ],
                        "correct": 0,
                        "hint": "Can a Cross-Encoder cache a single query-independent vector per document ahead of time?",
                        "explanation": "Joint token-level cross-attention makes Cross-Encoders accurate but compute-heavy per pair, ideal for Stage-2 top-K reranking.",
                    },
                ],
            },
            "l6-n5": {
                "name": "Citation Range",
                "topic": "Grounded Citations & Faithfulness",
                "archetype": "Text & Interpretation",
                "manual": {
                    "intuition": "Think of an open-book exam. A good answer cites a page for each claim and tells the reader when the book leaves a question open.",
                    "core": "The RAG Triad (RAGAS) audits: (1) Context Relevance (did retrieval fetch pertinent passages?), (2) Faithfulness / Groundedness (is every generated claim supported by retrieved context?), and (3) Answer Relevance (did it address the user's question?).",
                    "example": "Legal and clinical RAG assistants attach inline `[Source: Policy v3, p.14]` anchors to every claim and abstain when retrieval confidence falls below threshold.",
                    "pitfall": "Even with fresh context retrieved, an LLM's stale parametric memory may override retrieved facts (Knowledge Conflict) unless system prompts explicitly enforce 'prioritize provided sources and cite inline'.",
                    "source": "AIE1903 Lecture 6 — RAG Triad Evaluation, Faithfulness & Knowledge Conflict",
                },
                "questions": [
                    {
                        "id": "l6-n5-q1",
                        "prompt": "Within the RAG evaluation triad (Context Relevance, Faithfulness, Answer Relevance), what does Faithfulness (Groundedness) specifically measure?",
                        "options": [
                            "Whether every statement in the generated answer is factually supported by the retrieved passages without unsupported fabrication",
                            "Disk I/O throughput of the vector index",
                            "Character length of the user's prompt",
                            "Total number of chunks in the database",
                        ],
                        "correct": 0,
                        "hint": "Distinguish 'is the answer faithful to retrieved evidence?' from 'was retrieved evidence relevant?'",
                        "explanation": "Faithfulness audits claim-by-claim support against retrieved context, directly quantifying hallucination control.",
                    },
                    {
                        "id": "l6-n5-q2",
                        "prompt": "When newly retrieved company policy contradicts an LLM's older pretraining knowledge (Knowledge Conflict), how should a trustworthy RAG pipeline behave?",
                        "options": [
                            "Discard retrieved documents and trust pretrained memory",
                            "Instruct the model to prioritize retrieved evidence, attach inline `[Source]` citations, and abstain on unsupported claims",
                            "Randomly splice conflicting sentences together",
                            "Raise temperature so the model improvises freely",
                        ],
                        "correct": 1,
                        "hint": "The entire point of RAG is letting fresh, verifiable external evidence govern answers.",
                        "explanation": "Explicit evidence-priority instructions, inline citations, and faithfulness checks ensure fresh authoritative sources win over stale weights.",
                    },
                ],
            },
            "l6-n6": {
                "name": "Agent Command Keep",
                "topic": "Agent Planning & Tool Calling",
                "archetype": "Mechanism & Pipeline",
                "manual": {
                    "intuition": "A chat-only LLM is an advisor locked in a room; equipping it with search, code sandboxes, and APIs turns it into an autonomous Agent cycling through Thought -> Tool Call -> Observation until the job is verified.",
                    "core": "ReAct Agents iterate: `Thought` (decompose goal) -> `Tool Call` (emit schema-validated function name + JSON arguments) -> `Observation` (host runtime executes tool safely and returns output). Production guardrails require schema validation, step/budget caps, least-privilege sandboxes, and Human-in-the-Loop approval for destructive writes.",
                    "example": "Asked to compare test coverage across 3 commits, an agent calls `git_log` -> `pytest_cov` -> `render_chart`, grounding every number in real tool observations.",
                    "pitfall": "An LLM NEVER executes shell or SQL directly inside GPU weights—it only emits structured JSON tool-call intents; the host runtime enforces permissions, runs the tool, and returns the observation.",
                    "source": "AIE1903 Lecture 6 — ReAct Loop, Function Calling & Agent Safety Guardrails",
                },
                "questions": [
                    {
                        "id": "l6-n6-q1",
                        "prompt": "In modern LLM Function Calling / Tool Calling architectures, what does the language model itself actually output?",
                        "options": [
                            "It directly executes kernel shell commands and mutates SQL tables inside GPU VRAM",
                            "It outputs a structured tool-call intent (function name and schema-valid JSON arguments) that the external host validates and executes",
                            "It outputs raw PNG pixels only",
                            "It compiles external tool source code permanently into neural weights",
                        ],
                        "correct": 1,
                        "hint": "Separate the 'brain' proposing an action from the 'host runtime' enforcing permissions and running code.",
                        "explanation": "The LLM emits structured JSON call arguments; the host runtime validates permissions, executes the tool, and feeds back the Observation.",
                    },
                    {
                        "id": "l6-n6-q2",
                        "prompt": "When deploying an autonomous multi-step tool-calling Agent in production, which set of engineering guardrails is essential?",
                        "options": [
                            "Unlimited retry loops with root administrator write privileges",
                            "Max step/budget caps, strict JSON Schema validation, least-privilege sandboxing, prompt-injection isolation, and Human-in-the-Loop confirmation for irreversible writes",
                            "Hiding all tool error messages so the model never sees failures",
                            "Concatenating untrusted web pages directly into the highest-privilege system prompt",
                        ],
                        "correct": 1,
                        "hint": "Consider runaway loops, malformed args, untrusted tool outputs, and destructive actions.",
                        "explanation": "Production agents rely on bounded step budgets, schema checks, sandboxed least privilege, injection defenses, and HITL gates on high-impact actions.",
                    },
                ],
            },
        },
    },
})


def localize_faction(faction: dict[str, Any], lang: str = "zh") -> dict[str, Any]:
    out = deepcopy(faction)
    if normalize_lang(lang) == "en" and out.get("id") in FACTIONS_EN:
        out.update(deepcopy(FACTIONS_EN[out["id"]]))
    return out


def localize_ally(ally: dict[str, Any], lang: str = "zh") -> dict[str, Any]:
    out = deepcopy(ally)
    if normalize_lang(lang) == "en" and out.get("id") in ALLIES_EN:
        en_ally = ALLIES_EN[out["id"]]
        for k in ("name", "role", "talent_name", "talent_en", "assist_desc"):
            if k in en_ally:
                out[k] = en_ally[k]
        if "trial_questions" in out and "trial_questions" in en_ally:
            en_by_id = {q["id"]: q for q in en_ally["trial_questions"]}
            for q in out["trial_questions"]:
                if q["id"] in en_by_id:
                    eq = en_by_id[q["id"]]
                    q["prompt"] = eq["prompt"]
                    q["options"] = list(eq["options"])
                    q["hint"] = eq["hint"]
                    q["explanation"] = eq["explanation"]
    return out


def localize_boss(boss: dict[str, Any], lang: str = "zh") -> dict[str, Any]:
    out = deepcopy(boss)
    if normalize_lang(lang) == "en" and out.get("id") in BOSSES_EN:
        out.update(deepcopy(BOSSES_EN[out["id"]]))
    return out


def localize_chapter(ch: dict[str, Any], lang: str = "zh") -> dict[str, Any]:
    out = deepcopy(ch)
    if normalize_lang(lang) != "en":
        for nd in out.get("nodes", []):
            nd["archetype"] = localize_archetype(nd.get("archetype", ""), "zh")
        return out

    ch_en = BUILTIN_CHAPTERS_EN.get(out.get("id", ""))
    if ch_en:
        out["name"] = ch_en["name"]
        out["subtitle"] = ch_en["subtitle"]
        out["discipline"] = ch_en["discipline"]
        nodes_en = ch_en["nodes"]
        for nd in out.get("nodes", []):
            nd_en = nodes_en.get(nd["id"])
            if nd_en:
                nd["name"] = nd_en["name"]
                nd["topic"] = nd_en["topic"]
                nd["archetype"] = nd_en["archetype"]
                nd["manual"] = deepcopy(nd_en["manual"])
                q_by_id = {eq["id"]: eq for eq in nd_en["questions"]}
                for q in nd.get("questions", []):
                    eq = q_by_id.get(q["id"])
                    if eq:
                        q["prompt"] = eq["prompt"]
                        q["options"] = list(eq["options"])
                        q["hint"] = eq["hint"]
                        q["explanation"] = eq["explanation"]
            else:
                nd["archetype"] = localize_archetype(nd.get("archetype", ""), "en")
    else:
        for nd in out.get("nodes", []):
            nd["archetype"] = localize_archetype(nd.get("archetype", ""), "en")
    return out
