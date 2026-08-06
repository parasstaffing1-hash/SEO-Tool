from app.services.clustering import ClusterCandidate, cluster_keywords


def test_related_keywords_cluster_together():
    clusters = cluster_keywords(
        [
            ClusterCandidate("a", "seo reporting software", 1000, 70, "commercial"),
            ClusterCandidate("b", "best seo reporting software", 800, 65, "commercial"),
            ClusterCandidate("c", "rank tracker tool", 900, 60, "commercial"),
        ]
    )

    member_sets = [set(cluster.member_ids) for cluster in clusters]

    assert {"a", "b"} in member_sets
