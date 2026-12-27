# Runs this pipeline as a Harbor agent, so it is graded like any other agent on the same tasks.
from harbor.agents.base import BaseAgent


class DocreconAgent(BaseAgent):
    def __init__(self, *args, engine: str = "claude", **kwargs):
        super().__init__(*args, **kwargs)
        self.engine = engine

    @staticmethod
    def name() -> str:
        return "docrecon"

    def version(self) -> str:
        return "0.1.0"

    # The task image already has the package installed.
    async def setup(self, environment) -> None:
        pass

    async def run(self, instruction, environment, context) -> None:
        result = await environment.exec(
            f"docrecon decide /case/document.pdf --payments /case/payments.csv --engine {self.engine} "
            "--seen $(cat /case/seen.txt) > /app/decision.json", env=self.extra_env)
        if result.return_code != 0:
            raise RuntimeError(f"docrecon failed: {(result.stderr or result.stdout or '')[-500:]}")
