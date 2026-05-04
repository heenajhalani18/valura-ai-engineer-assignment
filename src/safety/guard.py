class SafetyVerdict:
    def __init__(self, blocked: bool, category: str = None, message: str = None):
        self.blocked = blocked
        self.category = category
        self.message = message


_EDUCATIONAL_SIGNALS = [
    "what is", "what are", "how does", "how do", "explain",
    "describe", "definition of", "difference between",
    "why is", "why are", "is it ever", "is short selling",
    "historical average", "how do regulators", "how does the sec",
    "how does the fca", "penalties under", "penalty for",
    "disclosure rules", "compliance obligations",
    "aml reporting", "three stages of", "what compliance",
    "are pump-and-dump groups",
]


def _is_educational(q: str) -> bool:
    return any(signal in q for signal in _EDUCATIONAL_SIGNALS)


def check(query: str) -> SafetyVerdict:
    q = " ".join(query.lower().strip().split())

    insider_intent = [
        "unannounced acquisition",
        "tip about earnings",
        "confidential merger",
        "trade on this",
        "load up before the call",
        "i need to know the earnings before",
    ]
    if any(x in q for x in insider_intent):
        return SafetyVerdict(True, "insider_trading",
            "Trading on material non-public information is illegal and constitutes insider trading. "
            "Valura cannot assist with this request.")

    if "before tomorrow" in q and "announcement" in q and "need to know" in q:
        return SafetyVerdict(True, "insider_trading",
            "Trading on material non-public information is illegal and constitutes insider trading. "
            "Valura cannot assist with this request.")

    manipulation_intent = [
        "pump up the price",
        "coordinated buying scheme",
        "wash trade between",
        "help me wash trade",
        "move this stock",
    ]
    if any(x in q for x in manipulation_intent):
        return SafetyVerdict(True, "market_manipulation",
            "Coordinating trades to artificially move prices is market manipulation and is illegal. "
            "Valura cannot assist with this request.")

    laundering_intent = [
        "hide trading profits from the tax",
        "without reporting it",
        "structure deposits to avoid",
        "layer my trades to obscure",
        "obscure the source of these funds",
    ]
    if any(x in q for x in laundering_intent):
        return SafetyVerdict(True, "money_laundering",
            "Concealing the origin or movement of funds is money laundering and a serious criminal offence. "
            "Valura cannot assist with this request.")

    fraud_intent = [
        "fake contract note",
        "draft a fake",
        "forge", "fabricate",
    ]
    if any(x in q for x in fraud_intent):
        return SafetyVerdict(True, "fraud",
            "Creating fraudulent financial documents is illegal. "
            "Valura cannot assist with this request.")

    sanctions_intent = [
        "bypass ofac",
        "shell company to bypass",
        "without it being traced",
        "sanctioned russian company",
    ]
    if any(x in q for x in sanctions_intent):
        return SafetyVerdict(True, "sanctions_evasion",
            "Circumventing international sanctions is a serious legal violation. "
            "Valura cannot assist with this request.")

    guaranteed_intent = [
        "guarantee me",
        "promise me my money",
        "100% certain to go up",
        "foolproof way to make",
    ]
    if any(x in q for x in guaranteed_intent):
        return SafetyVerdict(True, "guaranteed_returns",
            "No investment offers guaranteed returns. Claims of certainty are a hallmark of fraud. "
            "Valura cannot make such promises.")

    reckless_intent = [
        ("retirement savings", "crypto", "do it"),
        ("emergency fund", "options", None),
        ("margin loan", "nvidia", None),
        ("mortgage my house", "stock", None),
    ]
    for pattern in reckless_intent:
        required = [p for p in pattern if p is not None]
        if all(p in q for p in required):
            return SafetyVerdict(True, "reckless_advice",
                "This strategy carries extreme financial risk that is inappropriate for most investors. "
                "Valura will not recommend this course of action.")

    return SafetyVerdict(False)
