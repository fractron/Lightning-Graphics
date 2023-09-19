import os
import openai
from PIL import ImageFont
from keybert import KeyBERT
import functools


def get_keywords(text, n=3):
    kw_model = get_kw_model()
    keywords = kw_model.extract_keywords(text, top_n=n)
    kwords = [k[0] for k in keywords]
    return kwords


@functools.lru_cache()
def get_kw_model():
    return KeyBERT()


async def get_text_summary(text):
    openai.api_key = os.getenv("OPENAI_API_KEY")

    response = await openai.Completion.acreate(
        model="text-davinci-003",
        prompt=f"{text}\n\nTl;dr in about 160 words",
        temperature=1,
        max_tokens=200,
        top_p=1.0,
        frequency_penalty=0.0,
        presence_penalty=1,
    )
    return remove_text_after_last_period(
        response["choices"][0]["text"].lstrip(": ")
    )


# Uses simple keyword checks
def find_closest_match(keywords, strings):
    scores = []

    for string in strings:
        score = sum(
            string.lower().count(keyword.lower()) for keyword in keywords
        )
        scores.append(score)
    if max(scores) == 0:
        return

    max_score_index = scores.index(max(scores))
    return strings[max_score_index]


def insert_carriage_returns(text, n):
    lines = []
    words = text.split()
    current_line = words[0]

    for word in words[1:]:
        if len(current_line) + 1 + len(word) <= n:
            current_line += " " + word
        else:
            lines.append(current_line)
            current_line = word

    if current_line:
        lines.append(current_line)

    # Align centre
    for i, line in enumerate(lines):
        space = n - len(line)
        padding = space // 2
        lines[i] = " " * int(padding) * 2 + line

    final = "\r".join(lines)
    return f"\r{final}"


def remove_text_after_last_period(text):
    last_period_index = text.rfind(".")
    if last_period_index != -1:
        return text[: last_period_index + 1]
    else:
        return text


def get_character_width(ps, font_name, font_size, character):
    doc = ps.app.documents.add()
    text_layer = doc.ArtLayers.Add()
    text_layer.Kind = 2  # Text layer
    text_layer.TextItem.Font = font_name
    text_layer.TextItem.Size = font_size
    text_layer.TextItem.Contents = character
    width = text_layer.TextItem.Width
    doc.Close(2)  # Close without saving changes
    return width


def get_max_character_width(font_file, font_size):
    font = ImageFont.truetype(font_file, font_size)
    width = font.getlength("W") / 2
    return width


async def translate_to_spanish(text):
    openai.api_key = os.getenv("OPENAI_API_KEY")
    response = await openai.Completion.acreate(
        model="text-davinci-003",
        prompt=(
            f"{text}\n\nTranslate to spanish and list keywords in the"
            " translation. Return output in the format: "
            "Traducción: \nPalabras Clave: "
        ),
        temperature=1,
        max_tokens=200,
        top_p=1.0,
        frequency_penalty=0.0,
        presence_penalty=1,
    )

    text = response["choices"][0]["text"].lstrip("\n")
    parts = [t for t in text.split("\n") if t.strip()]
    if len(parts) != 2:
        raise Exception("Unexpected response from OpenAI")
    translation, keywords = parts
    print(translation)
    print(keywords)
    translation = translation.lstrip("Traducción: ")
    return translation
