from collections import Counter
from typing import Any

from textblob import TextBlob

# Chargement paresseux des modèles
_gliner_model = None
_spacy_model = None


def get_gliner_model():
    """Charge et retourne le modèle GLiNER (modèle de Deep Learning zero-shot NER)."""
    global _gliner_model
    if _gliner_model is None:
        try:
            from gliner import GLiNER
            # Modèle compact et performant (150 Mo) adapté au CPU
            _gliner_model = GLiNER.from_pretrained("urchade/gliner_small-v2.1")
        except Exception as e:
            print(f"[WARN] Impossible de charger GLiNER, fallback sur spaCy : {e}")
            _gliner_model = False
    return _gliner_model


def get_spacy_model():
    """Charge et retourne le modèle spaCy (utilisé en fallback)."""
    global _spacy_model
    if _spacy_model is None:
        import spacy
        try:
            _spacy_model = spacy.load("en_core_web_sm")
        except OSError:
            from spacy.cli import download
            download("en_core_web_sm")
            _spacy_model = spacy.load("en_core_web_sm")
    return _spacy_model


def extract_named_entities(text: str, max_entities_per_type: int = 5) -> dict[str, list[str]]:
    """
    Extrait les entités nommées clés à l'aide d'un modèle d'apprentissage profond :
    - PERSON : Dirigeants, diplomates, personnalités
    - ORGANIZATIONS : Gouvernements, armées, institutions internationales, ONG
    - COMPANIES : Entreprises commerciales, multinationales, firmes privées (détectées par le modèle sans liste en dur)
    - LOCATIONS : Pays, villes, régions, mers
    """
    if not text:
        return {"persons": [], "organizations": [], "companies": [], "locations": []}

    sample_text = text[:4000].strip()
    gliner = get_gliner_model()

    persons = []
    orgs = []
    companies = []
    locs = []

    if gliner:
        # GLiNER : Zero-Shot NER contextuel sans aucune liste prédéfinie
        labels = ["person", "company", "government organization", "organization", "location"]
        try:
            predictions = gliner.predict_entities(sample_text, labels, threshold=0.45)
            for ent in predictions:
                label = ent["label"]
                val = ent["text"].strip().replace("\n", " ")
                if len(val) <= 2:
                    continue

                if label == "person":
                    persons.append(val)
                elif label == "company":
                    companies.append(val)
                elif label in ("government organization", "organization"):
                    orgs.append(val)
                elif label == "location":
                    locs.append(val)
        except Exception as e:
            print(f"[WARN] Erreur prédiction GLiNER : {e}")
            gliner = False

    # Fallback spaCy si GLiNER n'est pas disponible
    if not gliner:
        nlp = get_spacy_model()
        doc = nlp(sample_text)
        for ent in doc.ents:
            clean_text = ent.text.strip().replace("\n", " ")
            if len(clean_text) <= 2:
                continue
            if ent.label_ == "PERSON":
                persons.append(clean_text)
            elif ent.label_ == "ORG":
                orgs.append(clean_text)
            elif ent.label_ in ("GPE", "LOC"):
                locs.append(clean_text)

    # Récupérer les entités les plus fréquentes sans doublons
    def top_unique(items: list[str]) -> list[str]:
        counts = Counter(items)
        return [item for item, _ in counts.most_common(max_entities_per_type)]

    return {
        "persons": top_unique(persons),
        "organizations": top_unique(orgs),
        "companies": top_unique(companies),
        "locations": top_unique(locs),
    }


def analyze_sentiment(text: str) -> dict[str, Any]:
    """
    Calcule la polarité et la subjectivité d'un texte via TextBlob.
    - polarity : [-1.0 (conflictuel/négatif), +1.0 (positif/apaisé)]
    - subjectivity : [0.0 (factuel), 1.0 (éditorial/opinion)]
    """
    if not text:
        return {
            "polarity": 0.0,
            "subjectivity": 0.0,
            "label": "Neutre",
            "narrative": "Le traitement médiatique reste sobre et neutre, centré sur le déroulement factuel des événements.",
        }

    blob = TextBlob(text[:8000])
    polarity = round(blob.sentiment.polarity, 3)
    subjectivity = round(blob.sentiment.subjectivity, 3)

    if polarity < -0.2:
        label = "Tension Forte"
        narrative = "La couverture médiatique relaie une vive inquiétude et un climat de forte hostilité."
    elif polarity < -0.05:
        label = "Tension Modérée"
        narrative = "Le ton des articles reflète des frictions diplomatiques notables et une préoccupation palpable."
    elif polarity > 0.2:
        label = "Très Favorable"
        narrative = "L'analyse des articles indique une forte bonne nouvelle et une dynamique de coopération très positive."
    elif polarity > 0.05:
        label = "Favorable"
        narrative = "La tonalité générale témoigne d'une évolution encourageante et de signaux diplomatiques constructifs."
    else:
        label = "Factuel"
        narrative = "Le traitement médiatique reste sobre et neutre, centré sur le déroulement factuel des événements."

    return {
        "polarity": polarity,
        "subjectivity": subjectivity,
        "label": label,
        "narrative": narrative,
    }


def analyze_article_nlp(title: str, text: str) -> dict[str, Any]:
    """
    Pipeline NLP complet combinant titre et corps de l'article :
    Extraction d'entités (GLiNER) et analyse de sentiment (TextBlob).
    """
    full_content = f"{title}\n\n{text}".strip()
    entities = extract_named_entities(full_content)
    sentiment = analyze_sentiment(full_content)

    return {
        "entities": entities,
        "sentiment": sentiment,
    }
