from app.strategy.entities import Setup, SetupState


def trigger_if_alertable(setup: Setup, threshold: int) -> bool:
    if setup.score >= threshold and setup.state in {SetupState.WATCH, SetupState.READY}:
        setup.state = SetupState.TRIGGERED
        return True
    return False
