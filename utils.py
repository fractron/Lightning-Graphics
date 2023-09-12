import csv
import pickle

import os
import aiohttp
import aiofiles
import openai
from PIL import Image, ImageFont


def get_image_from_openai(prompt):
    response = openai.Image.create(
        prompt=prompt,
        n=1,
        size="1024x1024",
    )
    return response["data"][0]["url"]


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


# Uses text similarity
# def find_closest_match(string, string_list):
#     best_match = None
#     best_score = 0

#     for candidate in string_list:
#         score = fuzz.ratio(string, candidate)
#         if score > best_score:
#             best_score = score
#             best_match = candidate
#     return best_match


def resize_image(file_path, basewidth=1080):
    img = Image.open(file_path)
    wpercent = basewidth / float(img.size[0])
    hsize = int((float(img.size[1]) * float(wpercent)))
    img = img.resize((basewidth, hsize), Image.LANCZOS)
    if not img.size == (1080, 1080):
        return
    img.save(file_path)
    return file_path


def save_obj_as_pickle(obj, file_path):
    with open(file_path, "wb") as pickle_file:
        pickle.dump(obj, pickle_file)


def load_obj_from_pickle(file_path):
    with open(file_path, "rb") as pickle_file:
        obj = pickle.load(pickle_file)
    return obj


async def create_session(headers={}, timeout=50, **kwargs):
    session_timeout = aiohttp.ClientTimeout(
        total=timeout * 1.5,
        sock_connect=timeout,
        sock_read=timeout,
    )
    return aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=False),
        timeout=session_timeout,
        headers=headers,
        **kwargs,
    )


def write_dict_to_csv(data, csv_file_path):
    with open(csv_file_path, "w+", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)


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


def get_safe_filename(text):
    return "".join(
        [c for c in text[:10] if c.isalpha() or c.isdigit() or c == " "]
    ).rstrip()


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
            " translation."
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


def save_to_psd(doc, ps, file_path):
    options = ps.PhotoshopSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)


def save_to_jpeg(doc, ps, file_path):
    options = ps.JPEGSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)


def save_to_png(doc, ps, file_path):
    options = ps.PNGSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)
