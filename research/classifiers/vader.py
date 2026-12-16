"""Same compound thresholds as the archived classifier."""
class Vader:
    version="vaderSentiment-3.3.2"
    prompt_hash="none"
    batch=128

    def __init__(self):
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        self.model=SentimentIntensityAnalyzer()

    def classify(self,texts):
        compound=[self.model.polarity_scores(t)["compound"] for t in texts]
        return [int(s>=.05)-int(s<=-.05) for s in compound]
