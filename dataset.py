import json
import os
import re

from utils.utils import save_obj_as_pickle


def create_dataset():
    data = {}
    for file in os.listdir("dataset"):
        if file.endswith(".json"):
            with open(f"dataset/{file}", "r") as f:
                d = json.loads(f.read())
                messages = d["messages"]
                for message in messages:
                    if message[0]["attachments"]:
                        key = clean_prompt(message[0]["content"])
                        value = message[0]["attachments"][0]["proxy_url"]
                        data[key] = value
                print(f"Collected {len(data)} records")
    print("Total records: ", len(data))
    save_obj_as_pickle(data, "lookup/midjourney.pkl")


def clean_prompt(prompt: str):
    prompt = prompt.replace("**", "")
    index_a = prompt.find(" -")
    index_b = prompt.find("\u2014")
    index = -1

    if index_a == -1:
        index = index_b
    elif index_b == -1:
        index = index_a
    else:
        index = min(index_a, index_b)
    if index != -1:
        prompt = prompt[:index]
    prompt = re.sub(r"<.*?>", "", prompt)
    return prompt.strip()


if __name__ == "__main__":
    create_dataset()
