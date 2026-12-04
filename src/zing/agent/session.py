from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage


class ChatSession:
    def __init__(self, model: BaseChatModel, system_prompt: str) -> None:
        self._model = model
        self._system = SystemMessage(system_prompt)
        self._history: list[BaseMessage] = []

    def reply(self, text: str) -> str:
        messages = [self._system, *self._history, HumanMessage(text)]
        result = self._model.invoke(messages)
        self._history += [HumanMessage(text), AIMessage(result.content)]
        return str(result.content)

    def reset(self) -> None:
        self._history.clear()
