# rule_tests.py
# Tests for the rule engine. In every case WE decided the correct label ahead of time,
# before running the engine. Run from the backend folder:  python rule_tests.py
#
# Three sets:
#   1. Quick sanity cases      - short made-up pairs, one per rule path
#   2. Messy-wording cases     - made-up pairs that copy wording patterns we saw in real extractions
#   3. Real pairs              - text copied from real extractions, labeled by a person (the score that matters)

from app.rules import compare_results, NOT_COMPARABLE, POTENTIALLY_COMPARABLE, NOT_ENOUGH_INFO

# Short names so the cases below are easy to read
NOT = NOT_COMPARABLE
POT = POTENTIALLY_COMPARABLE
NEI = NOT_ENOUGH_INFO


def make(metric, dataset, settings, definition="not reported"):
    # Builds one result entry like the ones the LLM extracts
    return {
        "metric": metric,
        "metric_definition": definition,
        "dataset": dataset,
        "evaluation_settings": settings,
    }


# ---------- Set 1: quick sanity cases ----------
# Each case: (name, task_a, result_a, task_b, result_b, correct label)
CASES = [
    ("identical setup",
     "Classify news articles by topic", make("Accuracy", "AG News", "5-fold cross validation"),
     "Classify news articles by topic", make("Accuracy", "AG News", "5-fold cross validation"),
     POT),

    ("metric name written differently",
     "Predict house prices", make("Pearson correlation", "Ames Housing", "held-out test split"),
     "Predict house prices", make("Pearson's correlation coefficient", "Ames Housing", "held-out test split"),
     POT),

    ("different metrics, same data",
     "Classify news articles by topic", make("Accuracy", "AG News", "5-fold cross validation"),
     "Classify news articles by topic", make("F1 score", "AG News", "5-fold cross validation"),
     NOT),

    ("macro vs weighted F1",
     "Classify reviews by sentiment", make("F1 score", "Yelp reviews", "test split", "macro averaged F1"),
     "Classify reviews by sentiment", make("F1 score", "Yelp reviews", "test split", "weighted F1 across classes"),
     NOT),

    ("10-fold vs 5-fold cross validation",
     "Classify news articles by topic", make("Accuracy", "AG News", "10-fold cross validation"),
     "Classify news articles by topic", make("Accuracy", "AG News", "5-fold cross validation"),
     NOT),

    ("different datasets",
     "Image classification", make("Accuracy", "ImageNet", "top-1 on the validation split"),
     "Image classification", make("Accuracy", "CIFAR-10", "top-1 on the validation split"),
     NOT),

    ("different tasks entirely",
     "Translate English text to French", make("Accuracy", "Reviews", "test split"),
     "Detect tumors in medical scans", make("Accuracy", "Reviews", "test split"),
     NOT),

    ("dataset not reported",
     "Classify news articles by topic", make("Accuracy", "not reported", "test split"),
     "Classify news articles by topic", make("Accuracy", "AG News", "test split"),
     NEI),

    ("settings not reported",
     "Classify news articles by topic", make("Accuracy", "AG News", "not reported"),
     "Classify news articles by topic", make("Accuracy", "AG News", "test split"),
     NEI),

    ("only one side says how F1 is averaged",
     "Classify reviews by sentiment", make("F1 score", "Yelp reviews", "test split", "macro averaged F1"),
     "Classify reviews by sentiment", make("F1 score", "Yelp reviews", "test split"),
     NEI),

    ("settings worded very differently",
     "Classify news articles by topic", make("Accuracy", "AG News", "evaluated once on the held-out portion"),
     "Classify news articles by topic", make("Accuracy", "AG News", "averaged over repeated random splits"),
     NEI),
]


# ---------- Set 2: messy-wording cases ----------
# These copy the wording patterns we saw in real extractions (long settings text, page notes,
# a method's role written into the settings) but with made-up content.
# The correct labels are what a person would say, not what the engine says.
TASK = "Predict which students will drop out of a course using their activity logs."
ACC_DEF = "Accuracy is the share of students whose outcome was predicted correctly."
GAIN_DEF = "Improvement is reported relative to the best-performing baseline."


def same_task(name, result_a, result_b, correct):
    # Both results come from the same paper, so they share one task
    return (name, TASK, result_a, TASK, result_b, correct)


HARDER_CASES = [
    same_task("same setup, high vs low enrollment courses",
              make("Accuracy", "university course logs", "high-enrollment courses using a held-out test split (page 4)", ACC_DEF),
              make("Accuracy", "university course logs", "low-enrollment courses using a held-out test split (page 4)", ACC_DEF),
              NOT),

    same_task("adult vs child test group",
              make("Accuracy", "adult learner test set (page 5)", "evaluation on the held-out group", ACC_DEF),
              make("Accuracy", "child learner test set (page 5)", "evaluation on the held-out group", ACC_DEF),
              NOT),

    same_task("method role written into the settings",
              make("Accuracy", "adult learner test set (page 5)", "benchmark across five measures", ACC_DEF),
              make("Accuracy", "adult learner test set (page 5)", "benchmark across five measures; next best method", ACC_DEF),
              POT),

    same_task("gain in accuracy vs gain in F1",
              make("Improvement on accuracy", "adult learner test set", "tested on unseen courses", GAIN_DEF),
              make("Improvement on F1", "adult learner test set", "tested on unseen courses", GAIN_DEF),
              NOT),

    same_task("two data sources described in different words",
              make("Accuracy", "records from one university (page 5)", "tested on unseen courses", ACC_DEF),
              make("Accuracy", "clickstream logs from an online platform (page 11)", "applied directly without retraining on the platform data", ACC_DEF),
              NOT),

    same_task("share of students vs average change",
              make("Percentage of students who dropped out after the redesign", "not reported", "comparison before and after the course redesign"),
              make("Average drop in weekly engagement after the redesign", "not reported", "comparison before and after the course redesign"),
              NOT),
]


# ---------- Set 3: real pairs ----------
# The task, dataset, metric and settings text below was copied from what the extractor
# produced for three public papers: Attention Is All You Need (T), Luong et al. attention (L),
# and the Vision Transformer (V). The correct labels are what a person would say after
# reading each paper's tables. This is the score that matters most.
T_TASK = "Propose and evaluate a sequence transduction model that relies entirely on attention (without recurrence or convolution) to improve translation quality and parallelization."
L_TASK = "exploring useful architectures for attention-based NMT by examining global and local attentional mechanisms"
V_TASK = "We show that this reliance on CNNs is not necessary and a pure transformer applied directly to sequences of image patches can perform very well on image classification tasks."

# Transformer paper strings
T_DEV_SET = "All metrics are on the English-to-German translation development set, newstest2013; beam search; no checkpoint averaging (page 9)."
T_PPL_DEF = "per-wordpiece, according to our byte-pair encoding"
T_FLOPS_DEF = "We estimate the number of floating point operations used to train a model by multiplying the training time, the number of GPUs used, and an estimate of the sustained single-precision floating-point capacity of each GPU 5."

# Vision Transformer strings
V_DEF = "We report mean and standard deviation of the accuracies, averaged over three fine-tuning runs."
V_SET_H = "pre-trained on JFT-300M; fine-tuned (averaged over three fine-tuning runs). For ImageNet results in Table 2, we fine-tuned at higher resolution: 518 for ViT-H/14, and used Polyak averaging 0.9999 (page 5)."
V_SET_L = "pre-trained on JFT-300M; fine-tuned (averaged over three fine-tuning runs). For ImageNet results in Table 2, we fine-tuned at higher resolution: 512 for ViT-L/16, and used Polyak averaging 0.9999 (page 5)."
V_SET_PLAIN = "pre-trained on JFT-300M; fine-tuned (averaged over three fine-tuning runs)."

REAL_PAIR_CASES = [
    # ----- Transformer paper -----
    ("Transformer big vs GNMT+RL, English-German test set",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     POT),

    ("Transformer English-German vs English-French (table rows)",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     T_TASK, make("BLEU", "English-to-French newstest2014", "newstest2014 test"),
     NOT),

    ("Transformer English-German vs English-French (text sentences)",
     T_TASK, make("BLEU", "WMT 2014 English-to-German translation task", "not reported"),
     T_TASK, make("BLEU", "WMT 2014 English-to-French translation task", "not reported"),
     NOT),

    ("Transformer test set vs development set",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     T_TASK, make("BLEU", "English-to-German newstest2013 (development set)", T_DEV_SET),
     NOT),

    ("Transformer BLEU vs perplexity on the same development set",
     T_TASK, make("BLEU", "English-to-German newstest2013 (development set)", T_DEV_SET),
     T_TASK, make("Perplexity (PPL)", "English-to-German newstest2013 (development set)", T_DEV_SET, T_PPL_DEF),
     NOT),

    ("Transformer base vs big on the development set",
     T_TASK, make("BLEU", "English-to-German newstest2013 (development set)", T_DEV_SET),
     T_TASK, make("BLEU", "English-to-German newstest2013 (development set)", "development set newstest2013"),
     POT),

    ("Transformer BLEU vs training cost, same row",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     T_TASK, make("Training Cost (FLOPs)", "English-to-German newstest2014", "newstest2014 test", T_FLOPS_DEF),
     NOT),

    ("parsing F1, both trained on WSJ only",
     T_TASK, make("WSJ 23 F1", "WSJ Section 23", "WSJ only, discriminative"),
     T_TASK, make("WSJ 23 F1", "WSJ Section 23", "WSJ only, discriminative"),
     POT),

    ("parsing F1, WSJ only vs semi-supervised",
     T_TASK, make("WSJ 23 F1", "WSJ Section 23", "WSJ only, discriminative"),
     T_TASK, make("WSJ 23 F1", "WSJ Section 23", "semi-supervised"),
     NOT),

    ("translation BLEU vs parsing F1",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     T_TASK, make("WSJ 23 F1", "WSJ Section 23", "WSJ only, discriminative"),
     NOT),

    # ----- Luong attention paper -----
    ("Luong winning system vs RNNsearch, same test set",
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014"),
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014"),
     POT),

    ("Luong base vs base + reverse + dropout, same test set",
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014"),
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014"),
     POT),

    ("Luong before vs after unknown word replacement",
     L_TASK, make("BLEU", "newstest2014 (page 5)", "Before unk replacement"),
     L_TASK, make("BLEU", "newstest2014 (page 5)", "After unk replacement"),
     NOT),

    ("Luong newstest2014 vs newstest2015",
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014; with unknown word replacement"),
     L_TASK, make("BLEU", "newstest2015", "NIST BLEU on newstest2015"),
     NOT),

    ("Luong English-German vs German-English on newstest2015",
     L_TASK, make("BLEU", "newstest2015", "NIST BLEU on newstest2015"),
     L_TASK, make("BLEU", "newstest2015 (page 5)", "WMT'15 German-English results"),
     NOT),

    # ----- across the Transformer and Luong papers -----
    ("Transformer vs Luong, both English-German test set",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     L_TASK, make("BLEU", "newstest2014", "tokenized BLEU on newstest2014; with unknown word replacement"),
     NEI),

    # ----- Vision Transformer paper -----
    ("ViT-H/14 vs ViT-L/16 on ImageNet (fine-tuned at 518 vs 512 resolution)",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("accuracy", "ImageNet", V_SET_L, V_DEF),
     NOT),

    ("ViT vs BiT-L on ImageNet (same table, settings not extracted)",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("accuracy", "ImageNet", "not reported", V_DEF),
     NEI),

    ("ViT-H/14 vs ViT-L/16 on CIFAR-10",
     V_TASK, make("accuracy", "CIFAR-10", V_SET_PLAIN, V_DEF),
     V_TASK, make("accuracy", "CIFAR-10", V_SET_PLAIN, V_DEF),
     POT),

    ("ViT ImageNet vs CIFAR-10",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("accuracy", "CIFAR-10", V_SET_PLAIN, V_DEF),
     NOT),

    ("ViT ImageNet vs ImageNet ReaL labels",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("accuracy", "ImageNet ReaL", V_SET_PLAIN, V_DEF),
     NOT),

    ("ViT ImageNet vs ObjectNet",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("top-1 accuracy", "ObjectNet", "following the evaluation setup in Kolesnikov et al. (2020)", "top-1 accuracy on ObjectNet benchmark."),
     NOT),

    ("ViT Table 2 vs Table 5 on ImageNet (different resolution and tricks)",
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     V_TASK, make("Top1 accuracy", "ImageNet", "pre-trained on ImageNet; fine-tuned at 384 resolution; results computed without additional techniques (Polyak averaging and 512 resolution images) (page 15).", "Top1 accuracy (in %). Models are fine-tuned at 384 resolution."),
     NOT),

    # ----- across fields -----
    ("translation BLEU vs image classification accuracy",
     T_TASK, make("BLEU", "English-to-German newstest2014", "newstest2014 test"),
     V_TASK, make("accuracy", "ImageNet", V_SET_H, V_DEF),
     NOT),
]


def run_tests(cases, title):
    passed = 0
    failed = []

    for name, task_a, result_a, task_b, result_b, correct in cases:
        answer = compare_results(task_a, result_a, task_b, result_b)
        if answer["label"] == correct:
            passed += 1
        else:
            failed.append((name, correct, answer))

    print(f"{title}: passed {passed} of {len(cases)} ({passed / len(cases):.0%})\n")

    for name, correct, answer in failed:
        print(f"FAILED: {name}")
        print(f"  correct label: {correct}")
        print(f"  engine said:   {answer['label']}")
        for reason in answer["reasons"]:
            print(f"    - {reason}")
        print()

    return passed, len(cases)


if __name__ == "__main__":
    sane_passed, sane_total = run_tests(CASES, "Quick sanity cases")
    messy_passed, messy_total = run_tests(HARDER_CASES, "Messy-wording cases")

    # one score for the two made-up sets
    made_passed = sane_passed + messy_passed
    made_total = sane_total + messy_total
    print(f"MADE-UP TOTAL: passed {made_passed} of {made_total} ({made_passed / made_total:.0%})\n")

    # the real-pair set is reported on its own, it is the honest accuracy number
    print("Now the real pairs. Failures here are the engine's real weak spots.\n")
    run_tests(REAL_PAIR_CASES, "Real pairs")