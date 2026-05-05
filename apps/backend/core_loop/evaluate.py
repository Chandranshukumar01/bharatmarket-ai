class DecisionEvaluator:
    """
    Primitive 3: Did the prediction improve outcome vs baseline?
    The only 'intelligence' required.
    """

    def compare(self, prediction: float, actual: float, baseline: float) -> float:
        # Simple delta calculation: Does reality beat the status quo?
        return (actual - baseline) / baseline


# Singleton
evaluator = DecisionEvaluator()
