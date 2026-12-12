"""Offline workflow driver. Routers receive only public features and a lazy fallback."""
from dataclasses import dataclass, field
from random import Random
from typing import Callable

Features = dict[str, str]
Router = Callable[[str, Features, Callable[[], str]], str]
BINARY = ("no", "yes")
REGION = ("north", "south", "west")
SIZE = ("small", "large")


@dataclass(frozen=True)
class Spec:
    labels: tuple[str, ...]
    schema: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class Tool:
    artifact: str
    retry_success: float


@dataclass(frozen=True)
class Domain:
    name: str
    steps: dict[str, Spec]
    tools: dict[str, Tool]
    workflow: Callable[["Session"], None]
    agent: Callable[[str, Features, int], str]
    check: Callable[[str, Features, int, str], bool]


@dataclass
class Session:
    domain: Domain
    revision: int
    sample: str
    rng: Random
    route: Router
    # Receipts stay on the simulator side of the router boundary.
    receipts: list[tuple[str, Features, str, bool]] = field(default_factory=list)
    artifact: str | None = None
    attempts: list[str] = field(default_factory=list)
    calls: int = 0
    failed: bool = False
    recovered: bool = False

    @property
    def hard(self) -> bool:
        return self.sample == "adversarial"

    @property
    def shifted(self) -> bool:
        return self.sample in ("shift", "adversarial")

    def chance(self, normal: float, shift: float) -> bool:
        return self.rng.random() < (shift if self.shifted else normal)

    def choose(self, step: str, **x: str) -> str:
        spec = self.domain.steps[step]
        # Draw even on cache hits so systems receive the same future randomness.
        slip, offset = self.rng.random(), self.rng.randrange(1, len(spec.labels))

        def fallback() -> str:
            self.calls += 1
            label = self.domain.agent(step, x, self.revision)
            if slip < 0.015:
                return spec.labels[(spec.labels.index(label) + offset) % len(spec.labels)]
            return label

        result = self.route(step, x.copy(), fallback)
        accepted = self.domain.check(step, x, self.revision, result)
        self.receipts.append((step, x, result, accepted))
        return result

    def tool(self, name: str) -> None:
        """A simulated service can time out. Retry once on its backup."""
        tool = self.domain.tools[name]
        self.attempts.append(name)
        if self.chance(.045, .12):
            self.failed = True
            self.attempts.append(f"{name}-backup")
            self.recovered = self.rng.random() < tool.retry_success
            if not self.recovered:
                return
        self.artifact = tool.artifact

    @property
    def success(self) -> bool:
        return all(r[3] for r in self.receipts) and self.artifact is not None


def run(domain: Domain, revision: int, sample: str, seed: int, route: Router) -> Session:
    session = Session(domain, revision, sample, Random(seed), route)
    domain.workflow(session)
    return session
