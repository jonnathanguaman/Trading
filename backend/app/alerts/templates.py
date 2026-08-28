from app.strategy.entities import Setup


def render_setup_alert(setup: Setup) -> str:
    reasons = "\n".join(f"- {r.type}: +{r.score} {r.detail}" for r in setup.reasons)
    targets = ", ".join(f"{target:.2f}" for target in setup.targets)
    return (
        f"{setup.symbol} {setup.direction.value} IFVG\n"
        f"Score: {setup.score} | RR: {setup.rr:.2f}\n"
        f"Entry: {setup.entry:.2f} | SL: {setup.stop:.2f} | TP: {targets}\n"
        f"HTF: {setup.htf_bias}\n"
        f"{reasons}"
    )
