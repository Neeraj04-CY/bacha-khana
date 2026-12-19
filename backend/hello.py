import os
from strands import Agent
from strands.models.openai import OpenAIModel

model = OpenAIModel(
    client_args={
        "api_key": os.environ["GEMINI_API_KEY"],
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    model_id="gemini-3.5-flash",
    params={"temperature": 0.2},
)

agent = Agent(
    model=model,
    system_prompt=(
        "You read messages from Indian wedding caterers about leftover food. "
        "Extract: dishes, quantity in plates, pickup location, and the time it's available until. "
        "Reply in short bullet points."
    ),
)

agent("120 plate dal makhani, paneer aur 300 roti bache hai, Gangapur Road lawns, 11:30 tak le jao")