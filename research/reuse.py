"""Track repeated URIs across distinct query hours without publishing identifiers."""
class Reuse:
    def __init__(self):
        self.first={}
        self.repeated=set()

    def observe(self,hour,records):
        before=len(self.repeated)
        for p in records:
            uri=p.get("uri")
            if isinstance(uri,str) and uri and self.first.setdefault(uri,hour)!=hour:
                self.repeated.add(uri)
        return len(self.repeated)-before
