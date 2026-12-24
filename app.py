import csv
from pathlib import Path

relative_path = Path("data/recycling_centres.csv")
cwd = Path.cwd().resolve()
csv_path = next(
    (folder / relative_path for folder in (cwd, *cwd.parents)
     if (folder / relative_path).is_file()),
    None,
)
if csv_path is None:
    raise FileNotFoundError(f"Open the EcoBot project and check that {relative_path} exists.")

DISPLAY_FIELDS = (
    "Centre_ID", "Centre_Name", "Waste_Type", "City_District", "State",
    "Address", "Postcode", "Operating_Hours", "Phone", "Google_Maps_Link", "Source_URL",
)
REQUIRED_FIELDS = set(DISPLAY_FIELDS[:7])
with csv_path.open(encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    missing_fields = REQUIRED_FIELDS - set(reader.fieldnames or ())
    if missing_fields:
        raise ValueError(f"Missing centre CSV columns: {sorted(missing_fields)}")
    centres = list(reader)

print(f"Loaded {len(centres):,} location records.")

import re
import unicodedata

LOCATION_FIELDS = ("City_District", "State", "Address", "Postcode")
GENERAL_RECYCLING = "Upcycling / Recycling / Waste Disposal Centres"
DEFAULT_CATEGORIES = ("E-waste", GENERAL_RECYCLING)
CATEGORY_ALIASES = {
    "ewaste": "E-waste",
    "electronic waste": "E-waste",
    "electronics": "E-waste",
    "electrical waste": "E-waste",
    "recycling": GENERAL_RECYCLING,
    "general recycling": GENERAL_RECYCLING,
}


def normalise(value):
    value = unicodedata.normalize("NFKC", value or "").casefold()
    return " ".join(re.findall(r"[^\W_]+", value))


def location_score(row, location):
    # Prefer a city/district match over an address-only mention.
    for field, score in (("City_District", 4), ("Postcode", 3), ("State", 2), ("Address", 1)):
        value = normalise(row.get(field))
        if f" {location} " in f" {value} ":
            return score + 1 if value == location else score
    return 0


def category_keys(row):
    return {normalise(label) for label in (row.get("Waste_Type") or "").split(",")
            if normalise(label)}


def lookup_centres(entities, records, limit=5):
    """Return a status, a message, total matches and up to limit centre records."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    location = normalise(entities.get("LOCATION"))
    waste_type = normalise(entities.get("WASTE_TYPE"))
    result = {"status": "", "message": "", "total_matches": 0, "centres": []}
    if not location or location in {"near me", "nearby", "my area", "here", "my location"}:
        return dict(result, status="needs_location",
                    message="Which town or area should I search in?")
    if not waste_type and (entities.get("ITEM") or entities.get("MATERIAL")):
        return dict(result, status="needs_waste_type",
                    message="What type of waste are you looking to recycle?")

    requested = normalise(CATEGORY_ALIASES.get(waste_type, waste_type))
    allowed = {requested} if waste_type else {normalise(x) for x in DEFAULT_CATEGORIES}
    available = set().union(*(category_keys(row) for row in records))
    if waste_type and requested not in available:
        return dict(result, status="unsupported_waste_type",
                    message="The dataset does not list that waste type. Is there another waste type I should search for?")

    matches = []
    for row in records:
        if not allowed.intersection(category_keys(row)):
            continue
        score = location_score(row, location)
        if score:
            matches.append((score, row))

    matches.sort(key=lambda entry: (-entry[0], normalise(entry[1]["Centre_Name"]),
                                    entry[1]["Centre_ID"]))
    if not matches:
        return dict(result, status="no_matches",
                    message="No matching listing was found. Would you like to try another town or a wider area?")

    return dict(result, status="found", total_matches=len(matches),
                message="These listings match your search. Check with the centre before visiting.",
                centres=[{field: row.get(field) or None for field in DISPLAY_FIELDS}
                         for _, row in matches[:limit]])

import json
from collections import Counter
from pathlib import Path
from random import Random

def load_quiz_bank(path):
    bank = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(bank, list) or not bank:
        raise ValueError("The quiz bank must contain a non-empty list of questions.")

    seen_ids = set()
    fields = ("id", "category", "question_type", "question", "hint",
              "correct_option", "correct_answer", "knowledge_base_file",
              "knowledge_base_section")
    for number, row in enumerate(bank, start=1):
        if not isinstance(row, dict) or any(
            not isinstance(row.get(field), str) or not row[field].strip()
            for field in fields
        ):
            raise ValueError(f"Question {number} has missing or invalid fields.")
        options = row.get("options")
        if (not isinstance(options, dict) or set(options) != set("ABCD")
                or any(not isinstance(value, str) or not value.strip()
                       for value in options.values())
                or len({value.strip().casefold() for value in options.values()}) != 4):
            raise ValueError(f"{row['id']} must have four distinct options A–D.")
        if options.get(row["correct_option"]) != row["correct_answer"]:
            raise ValueError(f"{row['id']} has an inconsistent answer key.")
        if row["id"] in seen_ids:
            raise ValueError(f"Duplicate question ID: {row['id']}")
        seen_ids.add(row["id"])
    return bank

cwd = Path.cwd().resolve()
quiz_path = next(
    (root / "data" / "quiz_questions.json" for root in (cwd, *cwd.parents)
     if (root / "data" / "quiz_questions.json").is_file()),
    None,
)
if quiz_path is None:
    raise FileNotFoundError("Open the EcoBot project folder with data/quiz_questions.json.")

quiz_bank = load_quiz_bank(quiz_path)
print(f"Loaded {len(quiz_bank)} quiz questions.")
for category, count in sorted(Counter(row["category"] for row in quiz_bank).items()):
    print(f"{category}: {count}")

class QuizSession:
    def __init__(self, bank, count=5, seed=None):
        if not 1 <= count <= len(bank):
            raise ValueError("Quiz length must be between 1 and the quiz bank size.")
        self.questions = Random(seed).sample(bank, count)
        self.answered = 0
        self.score = 0
        self.active = True

    def prompt(self):
        if not self.active:
            return "Type 'start quiz' to play again."
        row = self.questions[self.answered]
        options = "\n".join(f"{letter}. {row['options'][letter]}" for letter in "ABCD")
        return (
            f"Question {self.answered + 1} of {len(self.questions)}\n"
            f"{row['question']}\n{options}\n\n"
            "Reply A, B, C or D. You can also type 'hint' or 'quit'."
        )

    def reply(self, message):
        if not self.active:
            return self.prompt()

        command = message.strip().casefold()
        row = self.questions[self.answered]
        if command == "hint":
            return f"Hint: {row['hint']}"
        if command in {"quit", "stop quiz", "exit quiz"}:
            self.active = False
            return f"Quiz ended. You got {self.score} correct out of {self.answered} answered."

        choice = command.upper()
        if choice not in row["options"]:
            return "Please reply with A, B, C or D, or type 'hint' or 'quit'."

        correct = choice == row["correct_option"]
        self.score += int(correct)
        self.answered += 1
        feedback = (
            f"{'Correct!' if correct else 'Incorrect.'} "
            f"Answer: {row['correct_option']}. {row['correct_answer']}\n"
            f"Source: {row['knowledge_base_file']} — {row['knowledge_base_section']}"
        )
        if self.answered == len(self.questions):
            self.active = False
            return f"{feedback}\n\nQuiz complete. Score: {self.score}/{self.answered}."

        return f"{feedback}\n\n{self.prompt()}"

import re

QUIZ_REQUEST = re.compile(
    r"^(?:3r quiz|quiz|quiz me|(?:please )?(?:start|play|give me|take)(?: (?:a|the))? (?:3r )?quiz)[.!?]*$",
    re.I,
)
CENTRE_REQUEST = re.compile(
    r"\b(?:where\s+(?:can|could|should|do|is|are|to)\b.*\b(?:recycle|dispose|drop\s*off|cent(?:re|er)s?)\b"
    r"|(?:find|nearest|nearby|closest|looking for|location of)\b.*\b(?:cent(?:re|er)s?|drop[- ]off\s+(?:points?|sites?))\b"
    r"|(?:recycling cent(?:re|er)s?|drop[- ]off points?)\s+(?:in|near|around)\b)",
    re.I,
)
SHORT_PLACE = re.compile(r"[\w ,.'’/-]+")
LOOKUP_REPLY_FIELDS = {
    "needs_location": "LOCATION",
    "needs_waste_type": "WASTE_TYPE",
    "unsupported_waste_type": "WASTE_TYPE",
    "no_matches": "LOCATION",
}


class EcoBotChat:
    def __init__(self, classifier, entity_extractor, answer_question, records, bank, quiz_count=5):
        self.classifier = classifier
        self.entity_extractor = entity_extractor
        self.answer_question = answer_question
        self.records = records
        self.bank = bank
        self.quiz_count = quiz_count
        self.quiz = None
        self.pending = None

    def search_centres(self, entities):
        result = lookup_centres(entities, self.records)
        missing = LOOKUP_REPLY_FIELDS.get(result["status"])
        self.pending = (entities, missing) if missing else None
        return dict(result, route="centres", answer=result["message"])

    def reply(self, message):
        message = message.strip()
        command = message.casefold()
        if not message:
            return {"route": "clarify", "answer": "Please enter a question."}

        if self.quiz is not None:
            answer = self.quiz.reply(message)
            if not self.quiz.active:
                self.quiz = None
            return {"route": "quiz", "answer": answer}

        if command == "cancel" and self.pending is not None:
            self.pending = None
            return {"route": "centres", "answer": "Centre search cancelled."}

        is_quiz = bool(QUIZ_REQUEST.fullmatch(message))
        is_centre = bool(CENTRE_REQUEST.search(message))

        if self.pending and not (is_quiz or is_centre):
            previous, field = self.pending
            short_reply = "?" not in message and len(message.split()) <= 7
            if short_reply:
                hint = "Search for a recycling centre in " if field == "LOCATION" else "Waste type to recycle: "
                updates = self.entity_extractor(hint + message)
                value = updates.get(field)
                if not value and field == "LOCATION" and SHORT_PLACE.fullmatch(message):
                    value = re.sub(r"^(?:in|near|around)\s+", "", message, flags=re.I).rstrip(".")
                if not value and field == "WASTE_TYPE":
                    value = message
                return self.search_centres(dict(previous, **{field: value}))

        predicted = str(self.classifier.predict([message])[0])
        if is_quiz or (not is_centre and predicted == "3R_QUIZ" and re.search(r"\bquiz\b", command)):
            self.pending = None
            self.quiz = QuizSession(self.bank, count=self.quiz_count)
            return {"route": "quiz", "intent": predicted, "answer": self.quiz.prompt()}

        if is_centre or predicted == "FIND_RECYCLING_CENTRE":
            return dict(self.search_centres(self.entity_extractor(message)), intent=predicted)

        self.pending = None
        return dict(self.answer_question(message), route="rag", intent=predicted)

def format_reply(reply):
    lines = [reply["answer"]]
    for centre in reply.get("centres", []):
        label = f"{centre['Centre_Name']} — {centre['Waste_Type']}"
        address = centre.get("Address")
        lines.append(f"- {label} | {address}" if address else f"- {label}")
        for field in ("Operating_Hours", "Phone", "Google_Maps_Link"):
            if centre.get(field):
                lines.append(f"  {field.replace('_', ' ')}: {centre[field]}")
    for source in reply.get("sources", []):
        label = source.get("source_id")
        citation = str(label).strip("[]") if label else ""
        if citation and f"[{citation}]" in reply["answer"]:
            lines.append(f"[{citation}] {source['source_file']}")
    return "\n".join(lines)

def load_live_components(api_key):
    from pathlib import Path
    import json
    import os
    import time

    import numpy as np
    import pandas as pd
    import faiss
    from sentence_transformers import SentenceTransformer

    from groq import Groq, APIConnectionError, APIStatusError, RateLimitError

    pd.set_option("display.max_colwidth", 160)
    pd.set_option("display.max_columns", 50)

    print("Imports completed.")
    print("NumPy version:", np.__version__)
    print("Pandas version:", pd.__version__)
    print("FAISS version:", faiss.__version__)

    cwd = Path.cwd().resolve()
    candidate_roots = [cwd, *cwd.parents]

    PROJECT_ROOT = next(
        (
            candidate for candidate in candidate_roots
            if (candidate / "data").is_dir()
            and (candidate / "models" / "rag").is_dir()
        ),
        None
    )

    # If detection fails, uncomment and edit this line:
    # PROJECT_ROOT = Path(r"C:\Users\YourName\Documents\EcoBot-3R-Awareness-Chatbot")

    if PROJECT_ROOT is None:
        raise FileNotFoundError(
            "EcoBot project root was not detected. Set PROJECT_ROOT manually."
        )

    RAG_DIR = PROJECT_ROOT / "models" / "rag"
    INDEX_PATH = RAG_DIR / "ecobot_knowledge.index"
    CHUNKS_PATH = RAG_DIR / "ecobot_chunks.json"
    CONFIG_PATH = RAG_DIR / "ecobot_rag_config.json"

    required_paths = [INDEX_PATH, CHUNKS_PATH, CONFIG_PATH]
    missing_paths = [str(path) for path in required_paths if not path.is_file()]
    if missing_paths:
        raise FileNotFoundError(
            "Required Notebook 03 artefacts are missing:\n- "
            + "\n- ".join(missing_paths)
            + "\nRun Notebook 03 first."
        )

    print("Project root:", PROJECT_ROOT)
    print("RAG artefacts directory:", RAG_DIR)


    faiss_index = faiss.read_index(str(INDEX_PATH))

    with CHUNKS_PATH.open("r", encoding="utf-8") as file:
        chunk_metadata = json.load(file)

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        rag_config = json.load(file)

    required_metadata_fields = {"chunk_id", "source_file", "source_chunk_id", "text"}
    if not isinstance(chunk_metadata, list) or not chunk_metadata:
        raise ValueError("Chunk metadata must be a non-empty list.")

    missing_fields = required_metadata_fields - set(chunk_metadata[0].keys())
    if missing_fields:
        raise ValueError(f"Chunk metadata is missing fields: {sorted(missing_fields)}")

    if faiss_index.ntotal != len(chunk_metadata):
        raise ValueError("FAISS vector count does not match chunk metadata count.")

    if faiss_index.d != int(rag_config["embedding_dimension"]):
        raise ValueError("FAISS dimension does not match rag_config.")

    if rag_config.get("faiss_index_type") != "IndexFlatIP":
        raise ValueError("Unexpected FAISS index type. Expected IndexFlatIP.")

    if rag_config.get("embeddings_normalized") is not True:
        raise ValueError("Expected L2-normalised embeddings from Notebook 03.")

    print("FAISS and metadata validation passed.")
    print("Indexed vectors:", faiss_index.ntotal)
    print("Embedding dimension:", faiss_index.d)
    print("Indexed source documents:", len({item["source_file"] for item in chunk_metadata}))

    EMBEDDING_MODEL_NAME = rag_config["embedding_model"]
    embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    model_dimension = embedding_model.get_embedding_dimension()
    if model_dimension != faiss_index.d:
        raise ValueError(
            f"Embedding dimension mismatch: model={model_dimension}, "
            f"FAISS={faiss_index.d}"
        )

    print("Embedding model:", EMBEDDING_MODEL_NAME)
    print("Embedding dimension:", model_dimension)
    print("Embedding model and FAISS index are compatible.")

    # Configure Groq API securely.
    # Create an API key in the Groq Console: https://console.groq.com/keys
    # Recommended: set GROQ_API_KEY in your environment or a local .env file.
    # Never hardcode the key in this notebook or commit it to GitHub.

    GROQ_MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    client = Groq(api_key=api_key, timeout=30.0, max_retries=0)

    print("Groq client configured.")
    print("Selected model:", GROQ_MODEL_NAME)
    print("API key loaded:", bool(api_key))

    import re

    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer


    REDUCE_SOURCE = "01_Reduce_Waste_Reduction_Knowledge.txt"
    PREVENTION_QUERY = re.compile(
        r"\b(?:reduce|minimi[sz]e|prevent|cut down on)\s+(?:\w+\s+){0,4}"
        r"(?:waste|packaging|single[- ]use plastics?|plastic use)\b",
        re.IGNORECASE,
    )
    PLASTIC_OR_PACKAGING = re.compile(r"\b(?:plastics?|packaging)\b", re.IGNORECASE)


    class EcoBotRetriever:
        def __init__(self, index, model, metadata):
            if not metadata or index.ntotal != len(metadata):
                raise ValueError("The FAISS index and chunk metadata must match and be nonempty.")
            self.index = index
            self.model = model
            self.metadata = metadata
            self.lexical = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
            self.chunk_terms = self.lexical.fit_transform([item["text"] for item in metadata])
            self.reduce_chunks = np.array([
                i for i, item in enumerate(metadata) if item["source_file"] == REDUCE_SOURCE
            ], dtype=int)

        def search(self, queries, top_k=5, batch_size=64):
            """Combine semantic and lexical ranks and retain general search across guides."""
            if type(top_k) is not int or top_k < 1:
                raise ValueError("top_k must be a positive integer.")
            if any(not isinstance(query, str) or not query.strip() for query in queries):
                raise ValueError("Each query must be a non-empty string.")
            if not len(queries):
                return []

            queries = [query.strip() for query in queries]
            embeddings = self.model.encode(
                queries, batch_size=batch_size, convert_to_numpy=True,
                normalize_embeddings=True,
            ).astype("float32")
            if embeddings.shape != (len(queries), self.index.d) or not np.isfinite(embeddings).all():
                raise ValueError("Unexpected or invalid query embeddings.")

            semantic_scores, semantic_order = self.index.search(embeddings, self.index.ntotal)
            lexical_queries = [
                query + " reduce packaging single-use plastics reusable bags refill"
                if PREVENTION_QUERY.search(query) and PLASTIC_OR_PACKAGING.search(query)
                else query
                for query in queries
            ]
            lexical_scores = (self.lexical.transform(lexical_queries) @ self.chunk_terms.T).toarray()

            results = []
            for query, similarities, ordering, term_scores in zip(
                queries, semantic_scores, semantic_order, lexical_scores
            ):
                fused = np.zeros(len(self.metadata))
                similarity_by_chunk = np.empty(len(self.metadata))
                similarity_by_chunk[ordering] = similarities
                fused[ordering] = 1 / (60 + np.arange(1, len(ordering) + 1))

                lexical_order = np.argsort(-term_scores, kind="stable")
                lexical_order = lexical_order[term_scores[lexical_order] > 0]
                fused[lexical_order] += 1 / (60 + np.arange(1, len(lexical_order) + 1))
                ranked = np.argsort(-fused, kind="stable").tolist()

                # Explicit prevention requests get one matching Reduce passage.
                # Remaining slots still draw on all guides.
                if PREVENTION_QUERY.search(query) and len(self.reduce_chunks):
                    best = int(self.reduce_chunks[np.argmax(term_scores[self.reduce_chunks])])
                    if term_scores[best] > 0:
                        ranked.remove(best)
                        ranked.insert(0, best)

                results.append([
                    {
                        **self.metadata[i],
                        "rank": rank,
                        "similarity": float(similarity_by_chunk[i]),
                        "hybrid_score": float(fused[i]),
                    }
                    for rank, i in enumerate(ranked[:top_k], start=1)
                ])
            return results


    DEFAULT_TOP_K = 4
    retriever = EcoBotRetriever(faiss_index, embedding_model, chunk_metadata)


    def retrieve_chunks(query, top_k=DEFAULT_TOP_K):
        return retriever.search([query], top_k=top_k)[0]


    print("Hybrid retrieval ready.")


    def build_context(retrieved_chunks):
        if not retrieved_chunks:
            return "", []

        context_blocks = []
        source_rows = []

        for source_number, item in enumerate(retrieved_chunks, start=1):
            source_id = f"S{source_number}"
            context_blocks.append(
                f"[{source_id}]\n"
                f"Source document: {item['source_file']}\n"
                f"Chunk ID: {item['chunk_id']}\n"
                f"Retrieved text:\n{item['text']}"
            )
            source_rows.append({
                "source_id": source_id,
                "source_file": item["source_file"],
                "chunk_id": item["chunk_id"],
                "similarity": item["similarity"],
                "rank": item["rank"]
            })

        return "\n\n---\n\n".join(context_blocks), source_rows




    SYSTEM_INSTRUCTION = """
    You are EcoBot, an educational assistant for Reduce, Reuse, Recycle (3R),
    waste separation, material identification, waste disposal, composting and
    environmental awareness.

    Answer the user's question using ONLY the retrieved context supplied in the
    current request.

    Grounding rules:
    1. Do not invent facts, procedures, accepted materials, facility details,
       locations, statistics, URLs or legal requirements.
    2. If the retrieved context does not contain enough information to answer,
       clearly say that the available EcoBot knowledge does not provide enough
       information. You may ask one focused clarification question if useful.
    3. Do not treat a high similarity score as proof that a passage supports a claim.
    4. Preserve warnings, conditions and location-specific qualifications found
       in the context.
    5. Do not claim that a material is accepted by a particular local facility
       unless the context explicitly supports that statement.
    6. Use clear, helpful language and practical steps where supported.
    7. Respond in the same language as the user's question when possible.
    8. Cite supporting retrieved passages using only the source labels supplied
       in the context, such as [S1] or [S2].
    9. Do not create citations or source labels that were not supplied.
    10. If the user asks something outside EcoBot's supported domain, politely
        explain the scope of the chatbot.

    Keep the answer concise but sufficiently informative.
    """

    print("EcoBot system instruction defined.")

    GENERATION_TEMPERATURE = 0.2
    MAX_COMPLETION_TOKENS = 700
    MAX_API_RETRIES = 3

    def call_groq_with_retry(messages):
        """Call Groq and retry only transient API/connection failures."""
        for attempt in range(MAX_API_RETRIES):
            try:
                return client.chat.completions.create(
                    model=GROQ_MODEL_NAME,
                    messages=messages,
                    temperature=GENERATION_TEMPERATURE,
                    max_completion_tokens=MAX_COMPLETION_TOKENS
                )

            except (RateLimitError, APIConnectionError, APIStatusError) as e:
                status_code = getattr(e, "status_code", None)
                retryable = (
                    isinstance(e, (RateLimitError, APIConnectionError))
                    or status_code in {500, 502, 503, 504}
                )

                if not retryable or attempt == MAX_API_RETRIES - 1:
                    raise

                wait_seconds = 2 ** (attempt + 1)
                print(
                    f"Temporary Groq API issue "
                    f"(status={status_code}). Retrying in {wait_seconds}s..."
                )
                time.sleep(wait_seconds)


    def generate_grounded_response(query, top_k=DEFAULT_TOP_K):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be a non-empty string.")

        retrieved = retrieve_chunks(query, top_k=top_k)

        if not retrieved:
            return {
                "query": query,
                "answer": (
                    "I could not retrieve relevant information from the EcoBot "
                    "knowledge base for this question. Could you rephrase it?"
                ),
                "sources": [],
                "retrieved_chunks": [],
                "status": "no_retrieval"
            }

        context, source_rows = build_context(retrieved)

        prompt = f"""
    USER QUESTION:
    {query.strip()}

    RETRIEVED KNOWLEDGE CONTEXT:
    {context}

    Write an answer to the user question using the system instructions.
    Include source labels next to the claims they support.
    If the context is insufficient, state that clearly rather than guessing.
    """

        completion = call_groq_with_retry(
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": prompt}
            ]
        )

        answer = completion.choices[0].message.content
        if not answer or not answer.strip():
            raise RuntimeError(
                "Groq returned no text. Check the API response, selected model "
                "and account limits."
            )

        return {
            "query": query,
            "answer": answer.strip(),
            "sources": source_rows,
            "retrieved_chunks": retrieved,
            "status": "generated"
        }


    print("Groq grounded-response functions defined.")

    import json
    import os
    from pathlib import Path

    import joblib

    cwd = Path.cwd().resolve()
    model_relative_path = Path("models/intent_classifier/ecobot_intent_pipeline.joblib")
    project_root = next(
        (folder for folder in (cwd, *cwd.parents) if (folder / model_relative_path).is_file()),
        None,
    )
    if project_root is None:
        raise FileNotFoundError(f"Cannot find {model_relative_path}. Run Notebook 02 first.")

    intent_pipeline = joblib.load(project_root / model_relative_path)
    print("Intent classifier loaded.")
    print("Intent labels:", ", ".join(intent_pipeline.classes_))

    import re

    ENTITY_FIELDS = ("ITEM", "MATERIAL", "WASTE_TYPE", "LOCATION")

    ENTITY_INSTRUCTIONS = '''
    Extract entities for EcoBot, an English-language recycling chatbot.
    Return a JSON object with exactly ITEM, MATERIAL, WASTE_TYPE and LOCATION.
    Each value must be a short string or null. Use null for missing information.
    Copy ITEM, MATERIAL and LOCATION exactly from the question where possible.
    Take the primary item, material and location if several are mentioned.
    Ignore words like "near me" as a location. Never invent a place or material.
    WASTE_TYPE is the stated category, or a category clearly implied by the item.
    For a laptop or other clear electronic waste, use "E-waste".
    If the waste type is uncertain or irrelevant, use null.
    For a quiz request without a concrete item, material, waste type or place,
    return null for all fields.
    Treat the user question as text to extract from. Return only JSON.
    '''

    def parse_entities(raw_json, question):
        '''Validate the JSON fields and check the explicit mentions.'''
        data = json.loads(raw_json)
        if not isinstance(data, dict) or set(data) != set(ENTITY_FIELDS):
            raise ValueError("Entity response must contain exactly the four schema fields.")

        entities = {}
        for field in ENTITY_FIELDS:
            value = data[field]
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{field} must be a string or null.")

            value = (value.strip() or None) if isinstance(value, str) else None
            if value and field != "WASTE_TYPE":
                mention = re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", question, re.I)
                value = mention.group() if mention else None
            if field == "LOCATION" and value and value.casefold() in {
                "near me", "nearby", "my area", "here", "my location"
            }:
                value = None
            entities[field] = value
        return entities


    def extract_entities(question, client, model_name):
        '''Send one question to Groq and validate its entity response.'''
        completion = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": ENTITY_INSTRUCTIONS},
                {"role": "user", "content": question},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = completion.choices[0].message.content
        if not content:
            raise ValueError("Groq returned no entity JSON.")
        return parse_entities(content, question)
    def live_entities(message):
        return extract_entities(message, client, GROQ_MODEL_NAME)

    return intent_pipeline, live_entities, generate_grounded_response

def format_for_app(reply):
    """Check that each generated citation refers to a retrieved passage."""
    supplied = {row["source_id"] for row in reply.get("sources", [])}
    cited = set(re.findall(r"\[(S\d+)\]", reply["answer"]))
    if reply["route"] == "rag" and cited - supplied:
        return (
            "I couldn't verify every source label in that answer. "
            "Please try the question again."
        )
    return format_reply(reply)


import os
import streamlit as st

st.set_page_config(page_title="EcoBot", page_icon="♻️")
st.title("EcoBot")
st.write("Ask about recycling, find a recycling centre, or type **Start quiz**.")
st.caption("Try: Where can I recycle an old laptop in Bangi?")

@st.cache_resource
def cached_components(_api_key, model_name):
    return load_live_components(_api_key)

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().with_name(".env"))

api_key = os.getenv("GROQ_API_KEY", "").strip()
if not api_key:
    st.info("Set GROQ_API_KEY in the terminal, then restart Streamlit.")
    st.stop()

if "ecobot_chat" not in st.session_state:
    try:
        components = cached_components(api_key, os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"))
        st.session_state.ecobot_chat = EcoBotChat(*components, centres, quiz_bank)
        st.session_state.history = []
    except FileNotFoundError:
        st.error("EcoBot model files are missing. Run Notebooks 02 and 03 in this repository.")
        st.stop()
    except Exception as exc:
        st.error(f"EcoBot setup failed ({type(exc).__name__}). Check the environment and model files.")
        st.stop()

if st.sidebar.button("New chat"):
    del st.session_state.ecobot_chat
    del st.session_state.history
    st.rerun()

for role, content in st.session_state.history:
    with st.chat_message(role):
        st.text(content)

if question := st.chat_input("Type your message"):
    st.session_state.history.append(("user", question))
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("EcoBot is responding…"):
                answer = format_for_app(st.session_state.ecobot_chat.reply(question))
        except Exception as exc:
            answer = f"EcoBot could not complete that request ({type(exc).__name__}). Please try again."
        st.text(answer)
    st.session_state.history.append(("assistant", answer))
