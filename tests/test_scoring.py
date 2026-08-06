from app.services.scoring import ScoreInput, score_keywords


def test_easier_keyword_scores_higher():
    history = [
        {"month": "2025-01", "volume": 500},
        {"month": "2025-02", "volume": 550},
        {"month": "2025-03", "volume": 600},
        {"month": "2025-04", "volume": 650},
        {"month": "2025-05", "volume": 700},
        {"month": "2025-06", "volume": 800},
    ]

    results = score_keywords(
        [
            ScoreInput("easy", 1000, 5, 20, "commercial", history),
            ScoreInput("hard", 1000, 5, 80, "commercial", history),
        ]
    )

    assert results["easy"].opportunity_score > results["hard"].opportunity_score
    assert results["easy"].trend == "rising"
