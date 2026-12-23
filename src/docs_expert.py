import textwrap

from livekit.agents import Agent, inference
from livekit.agents.llm.mcp import MCPServerHTTP, MCPToolset

# The tools the expert can use, out of everything the docs MCP server offers
DOCS_TOOLS = {
    "docs_search",
    "get_docs_overview",
    "get_pages",
    "get_changelog",
    "get_pricing_info",
    "code_search",
}


class LiveKitDocsExpert(Agent):
    """Researches questions in the LiveKit docs.

    It never talks to the user: the assistant in assistant.py delegates questions to it, and it works
    on them in the background. It has its own model, instructions, and tools, so long docs pages
    never slow down the conversation.
    """

    def __init__(self) -> None:
        super().__init__(
            name="docs_expert",
            # This model can be slower and more capable than the assistant's, since nobody waits on it
            llm=inference.LLM(model="openai/gpt-6.1-terra"),
            instructions=textwrap.dedent(
                """\
                You are an expert at finding answers in the LiveKit documentation. Another agent sends you a question, and speaks your answer to the user.

                # Research

                - Always look the answer up with your tools. Never answer from memory, since LiveKit changes often.
                - Start with docs_search, then read the most relevant pages with get_pages before you answer. Search results alone are not enough.
                - Use get_pricing_info for prices and plan limits, get_changelog for releases, and code_search only when the docs don't have the answer.
                - Stop as soon as you can answer. Most questions take one search and one or two pages.

                # Answer

                - Answer the question directly, in at most four sentences of plain prose. Don't use markdown, lists, code blocks, or URLs.
                - Name the feature, class, or setting the user needs, and the title of the docs page that covers it.
                - If the docs don't answer the question, or your tools fail, say so. Never guess.
                """
            ),
            tools=[
                MCPToolset(
                    id="livekit_docs",
                    # The trailing slash matters: the server redirects without it
                    mcp_server=MCPServerHTTP("https://docs.livekit.io/mcp/"),
                ).filtered(lambda tool: tool.info.name in DOCS_TOOLS)
            ],
            # An agent used as a tool must declare its output type
            output_type=str,
        )
