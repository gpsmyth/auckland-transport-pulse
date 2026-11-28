import json
from collections import Counter

with open("data/raw/servicealerts/servicealerts_20261102T010222Z.json", encoding="utf-8", mode="r") as f:
    data = json.load(f)

    effects = []

    for entity in data["response"]["entity"]:
        effects.append(entity.get("alert", {}).get("effect"))

    # effects = [
    #     entity["alert"]["effect"]
    #     for entity in data["response"]["entity"]
    # ]

    # [
    #     expression
    #     for item in collection
    # ]

    print("Effects" + str(Counter(effects)))
    # print("Effects raw" + str(effects))

    effect_counts = Counter(effects)
    for effect, count in effect_counts.most_common():
        print(f"{count:4} {effect}")
