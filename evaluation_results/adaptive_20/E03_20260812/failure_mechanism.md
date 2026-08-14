# E03 post-hoc failure-mechanism audit

This is a post-hoc analysis of the frozen 20-case development artifacts. It does not change the pre-registered E03 decision.

- Explicit positive-topic coverage: 14/20.
- No detected topic: 6/20.
- Detected topic counts: {'child_behavior': 1, 'course_history': 1, 'psychosis': 2, 'risk': 1, 'sleep': 10}.
- Depression detected in the open answer: 0/20.
- Top IG topic after open answer: {'depression': 20}.
- Top-vs-second IG margin: min 0.042, median 0.043, max 0.077 bits.
- Full target sequence changed in 20/20 cases, but first target changed in 0/20.

The mechanism is representational rather than a total absence of intake information: the exact-match lexicon recognized mostly sleep, while expressions such as “提不起劲”, “数数和检查门锁”, and “爸妈往饭里放药” were not mapped to their candidate concepts. Even when psychosis or risk evidence was recognized, depression remained the highest expected-information-gain target.

E03b must not add phrases copied from these 20 responses. Candidate aliases or a deterministic concept extractor should be derived only from paper930 or a frozen external ontology, tested before another model run, and evaluated again on development data while holdout/test remain sealed.
