from collections import defaultdict, Counter


class DuplicateIndex:

    def __init__(self):
        self.buckets = defaultdict(set)
        self.exact_hashes = defaultdict(set)
        self.fingerprints = {}

    @staticmethod
    def hash_keys(value):
        for band in range(8):
            yield (
                band,
                (value >> (band * 6)) & 65535
            )

    def add(self, video_id, fingerprint):

        if video_id in self.fingerprints:
            raise ValueError("Video ID already indexed")

        self.fingerprints[video_id] = fingerprint

        self.exact_hashes[
            fingerprint["sha256"]
        ].add(video_id)

        for position, sample in enumerate(
            fingerprint["samples"]
        ):
            for value in sample["hashes"]:
                for key in self.hash_keys(value):
                    self.buckets[key].add(
                        (video_id, position)
                    )

    def search(self, fingerprint, min_votes=3):

        exact = self.exact_hashes.get(
            fingerprint["sha256"], set()
        )

        votes = Counter()

        for position, sample in enumerate(
            fingerprint["samples"]
        ):
            frame_candidates = set()

            for value in sample["hashes"]:
                for key in self.hash_keys(value):
                    for video_id, indexed_position in (
                        self.buckets.get(key, ())
                    ):
                        offset = indexed_position - position

                        frame_candidates.add(
                            (video_id, offset)
                        )

            votes.update(frame_candidates)

        best_votes = defaultdict(int)

        for (video_id, offset), count in votes.items():
            best_votes[video_id] = max(
                best_votes[video_id], count
            )

        candidates = {
            video_id
            for video_id, count in best_votes.items()
            if count >= min_votes
        }

        candidates.update(exact)

        return sorted(
            candidates,
            key=lambda video_id: (
                video_id in exact,
                best_votes[video_id]
            ),
            reverse=True
        )

    def stats(self):
        return {
            "indexed_videos": len(self.fingerprints),
            "unique_file_hashes": len(self.exact_hashes),
            "hash_buckets": len(self.buckets),
            "index_entries": sum(
                len(entries)
                for entries in self.buckets.values()
            )
        }
