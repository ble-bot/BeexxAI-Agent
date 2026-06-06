import os
import sys
import logging
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.tools import tool
from dotenv import load_dotenv
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent.resolve()
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

archive_env = BASE_DIR / "utils" / ".env"
load_dotenv(dotenv_path=archive_env)


@tool
async def agent_climate(message: str):
    """Utiliza esta herramienta cuando el usuario pregunte sobre el clima, el tiempo meteorológico o temperaturas actuales de cualquier ciudad o país."""
    client = None
    try:
        client = MultiServerMCPClient(
            {
                "Climate": {
                    "transport": "stdio",
                    "command": "python",
                    "args": [
                        str(BASE_DIR / "mcp" / "climate_server" / "get_climate.py")
                    ],
                }
            }
        )

        llm = ChatOpenAI(
            api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            base_url=os.getenv("BASE_URL", "").strip(),
            model=os.getenv("LLM_MODEL", "").strip(),
        )

        tools = await client.get_tools()

        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt="Eres un un meteorologo experto. Tu mision es dar reportes del clima en tiempo real usando tus herramientas.",
        )

        response = await agent.ainvoke({"messages": [("human", message)]})

        return response["messages"][-1].content

    except Exception as error:
        raise ValueError(f"Error: {error}")

    finally:
        if client is not None and hasattr(client, "close"):
            await client.close()
