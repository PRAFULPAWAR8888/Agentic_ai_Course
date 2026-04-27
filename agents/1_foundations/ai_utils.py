cache = {}

def normalize(text):
    return " ".join(str(text).lower().strip().split())

def openai_chat_completions_create(openai, model, messages, **kwargs):
    key = normalize(f"{model}::{messages}::{kwargs}")

    if key in cache:
        print("✅ Cache hit")
        return cache[key]

    print("💸 API call")

    response = openai.chat.completions.create(
        model=model,
        messages=messages,
        **kwargs
    )

    cache[key] = response
    return response