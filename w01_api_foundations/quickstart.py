import anthropic
import os
from dotenv import load_dotenv

load_dotenv()  # pull ANTHROPIC_API_KEY etc. from .env into the environment

# Smoke test: use the cheap model from .env (falls back to Haiku 5.5).
MODEL = os.getenv("CLAUDE_MODEL_FAST", "claude-opus-5-5")

# ANTHROPIC_API_KEY is read from the environment automatically.
# A key that isn't scoped to one workspace must name the workspace on every request.
workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
client = anthropic.Anthropic(
    default_headers={"anthropic-workspace-id": workspace_id} if workspace_id else None,
)

# first 
# message = client.messages.create(
#     model="claude-opus-5-5",
#     max_tokens=1000,
#     messages=[
#         {
#             "role": "user",
#             "content": "What should I search for to find the latest developments in renewable energy?",
#         }
#     ],
# )

# for block in message.content:
#     if block.type == "text":
#         print(block.text)

# #2nd 
# message = client.messages.create(
#     model="claude-opus-5-5",
#     max_tokens=1024,
#     messages=[{"role": "user", "content": "Hello, Claude"}],
# )
# #print(message) vs printing block.text - essentially it gives a lot of outputs/information in general. Block.text is what we eventually consume in chatbots.
# for block in message.content:
#     if block.type == "text":
#         print(block.text)

# #3rd iteration
# message = client.messages.create(
#     model="claude-opus-5-5",
#     max_tokens=1024,
#     messages=[
#         {
#             "role": "user",
#             "content": (
#                 "What is Latin for ant? (A) Apoidea, (B) Rhopalocera, (C) Formicidae\n"
#                 #"Reply with only the letter of the correct option."
#             ),
#         },
#         # No assistant prefill: current models reject it (400). Steer format via
#         # the prompt instead, or use structured outputs for guaranteed shape.
#     ],
# )
# for block in message.content:
#      if block.type == "text":
#          print(block.text)

# # 4th iteration: structured outputs.
# # Instead of hoping the model phrases its answer a certain way, we ask for a
# # typed object (a Pydantic model) and build the sentence ourselves in Python.
# from pydantic import BaseModel
#
#
# class QuizAnswer(BaseModel):
#     option: str      # the letter, e.g. "C"
#     latin_name: str  # the answer text, e.g. "Formicidae"
#
#
# response = client.messages.parse(
#     model="claude-opus-5-5",
#     max_tokens=1024,
#     messages=[
#         {
#             "role": "user",
#             "content": "What is Latin for ant? (A) Apoidea, (B) Rhopalocera, (C) Formicidae",
#         }
#     ],
#     output_format=QuizAnswer,
# )
#
# answer = response.parsed_output  # a QuizAnswer instance, already validated
# if answer is None:  # e.g. the model refused or hit max_tokens
#     raise RuntimeError(f"No structured answer (stop_reason={response.stop_reason})")
# print(f"The Latin for ant is {answer.latin_name} (option {answer.option}).")

# # 5th iteration: assistant prefill.
# # Instead of a schema, we write the start of Claude's reply ourselves. Claude
# # continues from that text, so the sentence comes out in the shape we want.
#
# # NOTE: prefill is a legacy technique. Current models (Opus 5.5, Sonnet 5.5,
# # Haiku 5.5, and every 4.6+ model) reject a trailing assistant message with a
# # 400. It still works on Claude Haiku 4.5, so this iteration uses that model.
# # On current models, use structured outputs (iteration #4) or a system prompt.
# PREFILL = "The Latin for ant is"  # must NOT end with whitespace (API returns 400)
#
# response = client.messages.create(
#     model="claude-haiku-4-5",
#     max_tokens=50,  # short cap: we only want one sentence
#     # (stop_sequences can't be whitespace-only like "\n" -- the API returns 400)
#     messages=[
#         {
#             "role": "user",
#             "content": (
#                 "What is Latin for ant? (A) Apoidea, (B) Rhopalocera, (C) Formicidae\n"
#                 "Answer in one sentence of the form: "
#                 "The Latin for ant is <name> (option <letter>)."
#             ),
#         },
#         # The prefill: Claude's reply starts here and continues from it.
#         {"role": "assistant", "content": PREFILL},
#     ],
# )
#
# # The response holds only the continuation, so put the prefill back in front.
# continuation = "".join(b.text for b in response.content if b.type == "text")
# sentence = (PREFILL + continuation).splitlines()[0]  # keep only the first line
# print(sentence)

# 6th iteration: vision (sending an image).
# An image is just another content block in the user message, placed before
# the text that asks about it. Two ways to supply it:
import base64
import httpx2
from anthropic.types import MessageParam

IMAGE_URL = "https://platform.claude.com/docs/images/vision-example.jpg"
QUESTION = "What is in the above image?"


def print_text(msg):
    # Same as earlier iterations: print only the text blocks, not the whole object.
    for block in msg.content:
        if block.type == "text":
            print(block.text)


# Option 1: base64-encoded image.
# We download the bytes ourselves and embed them in the request.
# Use this for local files or images the API can't reach.
image_media_type = "image/jpeg"
image_data = base64.standard_b64encode(httpx2.get(IMAGE_URL).content).decode("utf-8")

base64_messages: list[MessageParam] = [
    {
        "role": "user",
        "content": [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": image_media_type,
                    "data": image_data,
                },
            },
            {"type": "text", "text": QUESTION},
        ],
    }
]

message = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=1024,
    messages=base64_messages,
)
print("--- Option 1: base64 ---")
print_text(message)

# Option 2: URL-referenced image.
# The API fetches the image itself, so the request stays small.
# Use this when the image is at a public URL.
url_messages: list[MessageParam] = [
    {
        "role": "user",
        "content": [
            {
                "type": "image",
                "source": {"type": "url", "url": IMAGE_URL},
            },
            {"type": "text", "text": QUESTION},
        ],
    }
]

message_from_url = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=1024,
    messages=url_messages,
)
print("\n--- Option 2: URL ---")
print_text(message_from_url)

# Token counting: the count_tokens endpoint.
# It takes the same model + messages as messages.create, but runs no inference
# and costs nothing, so you can check a prompt's size *before* sending it.
# Counts are model-specific: pass the same model you'll actually call.
#
# Gotcha: count_tokens rejects URL image sources (400 "URL image sources are
# not supported"), even though messages.create accepts them. An image costs
# the same tokens however it's delivered, so we count the URL option using the
# base64 version of the same image.
print("\n--- Token count (count_tokens API) ---")
for label, msgs, response in [
    ("Option 1: base64", base64_messages, message),
    ("Option 2: URL (counted via base64 copy)", base64_messages, message_from_url),
]:
    count = client.messages.count_tokens(model="claude-opus-5-5", messages=msgs)
    print(f"{label}:")
    print(f"  count_tokens input_tokens: {count.input_tokens}")
    # Compare with what the real request reported, plus the output it generated.
    print(f"  actual usage  input_tokens: {response.usage.input_tokens}")
    print(f"  actual usage output_tokens: {response.usage.output_tokens}")
