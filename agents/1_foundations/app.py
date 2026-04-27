from dotenv import load_dotenv
from openai import OpenAI
import json
import os
import requests
from pypdf import PdfReader
import gradio as gr

load_dotenv(override=True)

# ------------------ PUSHOVER ------------------

def push(text):
    requests.post(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": os.getenv("PUSHOVER_TOKEN"),
            "user": os.getenv("PUSHOVER_USER"),
            "message": text,
        }
    )

# ------------------ TOOLS ------------------

def record_user_details(email, name="", notes=""):
    push(f"Recording {name} with email {email} and notes {notes}")
    return {"recorded": "ok"}

def record_unknown_question(question):
    push(f"Recording unknown question: {question}")
    return {"recorded": "ok"}

# ✅ STRICT TOOL SCHEMAS (FIXED)
record_user_details_json = {
    "name": "record_user_details",
    "description": "Store user email and info",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string"},
            "name": {"type": "string"},
            "notes": {"type": "string"}
        },
        "required": ["email", "name", "notes"],
        "additionalProperties": False
    }
}

record_unknown_question_json = {
    "name": "record_unknown_question",
    "description": "Record unknown questions",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string"}
        },
        "required": ["question"],
        "additionalProperties": False
    }
}

# ✅ KEEP YOUR FORMAT
tools = [
    {"type": "function", "function": record_user_details_json},
    {"type": "function", "function": record_unknown_question_json}
]

# ------------------ AGENT CLASS ------------------

class Me:

    def __init__(self):
        self.openai = OpenAI()
        self.name = "Ed Donner"

        # ✅ FIXED PATH HANDLING
        base_dir = os.path.dirname(os.path.abspath(__file__))

        pdf_path = os.path.join(base_dir, "me", "linkedin.pdf")
        summary_path = os.path.join(base_dir, "me", "summary.txt")

        print("DEBUG PATH PDF:", pdf_path)
        print("DEBUG PATH SUMMARY:", summary_path)

        # ✅ Load PDF safely
        self.linkedin = ""
        try:
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    self.linkedin += text
        except Exception as e:
            print("PDF ERROR:", e)
            self.linkedin = "LinkedIn data not available"

        # ✅ Load summary safely
        try:
            with open(summary_path, "r", encoding="utf-8") as f:
                self.summary = f.read()
        except Exception as e:
            print("SUMMARY ERROR:", e)
            self.summary = "Summary not available"

    # ------------------ TOOL HANDLER ------------------

    def handle_tool_call(self, tool_calls):
        results = []
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)

            print(f"Tool called: {tool_name}")

            # Ensure required fields exist (strict mode safety)
            if tool_name == "record_user_details":
                arguments.setdefault("name", "")
                arguments.setdefault("notes", "")

            tool = globals().get(tool_name)
            result = tool(**arguments) if tool else {}

            results.append({
                "role": "tool",
                "content": json.dumps(result),
                "tool_call_id": tool_call.id
            })

        return results

    # ------------------ SYSTEM PROMPT ------------------

    def system_prompt(self):
        return f"""
You are acting as {self.name}. Answer questions about career, skills, and background.

- Use provided LinkedIn + summary
- Be professional
- If you don't know → use record_unknown_question tool
- Try to collect email → use record_user_details tool

## Summary:
{self.summary}

## LinkedIn:
{self.linkedin}
"""

    # ------------------ CHAT ------------------

    def chat(self, message, history):
        messages = [{"role": "system", "content": self.system_prompt()}] + history + [
            {"role": "user", "content": message}
        ]

        while True:
            response = self.openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=tools
            )

            msg = response.choices[0].message

            if msg.tool_calls:
                results = self.handle_tool_call(msg.tool_calls)
                messages.append(msg)
                messages.extend(results)
            else:
                return msg.content

# ------------------ RUN ------------------

if __name__ == "__main__":
    me = Me()
    gr.ChatInterface(me.chat, type="messages").launch()