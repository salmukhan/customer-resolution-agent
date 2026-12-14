import json
from enum import Enum

from openai import OpenAI
from pydantic import BaseModel

from config import INTENT_MODEL
from openai_client import openai_client

SAMPLE = [json.loads(line) for line in open("data/bitext_sample.jsonl")]
INTENTS = sorted({row["intent"] for row in SAMPLE})
Intent = Enum("Intent", {name: name for name in INTENTS})


class Prediction(BaseModel):
    intent: Intent


PROMPT = "Classify the customer support message into exactly one intent.\n\nMessage: {text}"


def classify(client: OpenAI, text: str) -> str:
    resp = client.responses.parse(
        model=INTENT_MODEL,
        input=PROMPT.format(text=text),
        text_format=Prediction,
    )
    return resp.output_parsed.intent.value


def intent_accuracy(client: OpenAI, rows: list[dict]) -> float:
    counter = 0
    for i, row in enumerate(rows, 1):
        predicted = classify(client, row["instruction"])
        if i % 50 == 0:
            print(f"{i}/{len(rows)}")
        if row["intent"] == predicted:
            counter += 1
        else:
            print(f"MISS: {row['instruction']}\n  gold: {row['intent']}\n  got:  {predicted}")
    return counter / len(rows)


if __name__ == "__main__":
    print(f"intent accuracy: {intent_accuracy(openai_client(), SAMPLE):.2f}")
