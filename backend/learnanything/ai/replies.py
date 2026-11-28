#reading model replies, the think filter for streamed text
openTag = "<think>"
closeTag = "</think>"


#drops think spans from a stream of text pieces, some models write them inline
class ThinkFilter:

    def __init__(self):
        self.buf = ""
        self.inside = False

    #take the next piece and give back the text that is safe to show
    def feed(self, piece):
        self.buf += piece
        out = []
        while self.buf:
            if self.inside:
                end = self.buf.find(closeTag)
                if end < 0:
                    self.buf = self.buf[-8:]
                    return "".join(out)
                self.buf = self.buf[end + 8:].lstrip()
                self.inside = False
                continue
            start = self.buf.find(openTag)
            if start < 0:
                #keep a possible half tag at the end for the next piece
                keep = 0
                for k in range(1, 7):
                    if self.buf.endswith(openTag[:k]):
                        keep = k
                out.append(self.buf[:len(self.buf) - keep])
                self.buf = self.buf[len(self.buf) - keep:]
                return "".join(out)
            out.append(self.buf[:start])
            self.buf = self.buf[start + 7:]
            self.inside = True
        return "".join(out)

    #end of the stream, a held back half tag was not a tag after all
    def flush(self):
        rest = self.buf
        if self.inside:
            rest = ""
        self.buf = ""
        return rest
