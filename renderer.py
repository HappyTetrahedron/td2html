import sys
import json

class Reader:
    def __init__(self, in_stream):
        self.in_stream = in_stream
        self.line = None
        self.pos = 0
        self.lineNo = 0

    def getPos(self):
        if self.pos >= len(self.line):
            self._toNextLine()
        return self.pos

    def readCharacter(self):
        ch = self.peekCharacter()
        self.pos = self.pos + 1
        self._checkLineEnd()
        return ch
    
    def peekCharacter(self):
        if self.isEof():
            return None
        if self.line == None:
            self._toNextLine()
        self._checkLineEnd()
        return self.line[self.pos]
    
    def peekLine(self):
        return self.line

    def peekMulti(self, n):
        if self.isEof():
            return None
        c = self.peekCharacter()
        if self.pos >= len(self.line) - n:
            return self.line[self.pos:]
        return self.line[self.pos:self.pos+n]
    
    def isEof(self):
        return self.line == ""
    
    def cry(self, message):
        raise ValueError("Error in line {} col {}: {}".format(self.lineNo, self.pos, message))
    
    def _checkLineEnd(self):
        if self.pos >= len(self.line):
            self._toNextLine()

    def _toNextLine(self):
        newline = self.in_stream.readline()
        self.pos = 0
        self.lineNo = self.lineNo + 1
        if newline != "" and not newline.endswith('\n'): # no newline at end of file
            newline = newline + '\n'
        self.line = newline.replace('\t', '    ')


def not_newline(char):
    return char != "\n"


class Lexer:
    TOKEN_LINE_END = "line_end"
    TOKEN_COMMENT = "comment"
    TOKEN_SECTION_TITLE = "section_title"
    TOKEN_META_BOUNDARY = "meta_boundary"
    TOKEN_META_LINE = "meta_line"
    TOKEN_CHORD = "chord"
    TOKEN_TEXT = "text"
    def __init__(self, reader):
        self.reader = reader

    def readToken(self):
        if self.reader.isEof():
            return None
        ch = self.reader.peekCharacter()
        if ch == "\n":
            return self._readLineEnd()
        if ch == "[":
            return self._readChord()
        if self.reader.getPos() == 0:
            if ch == "%":
                return self._readMetaLine()
            if ch == "#":
                return self._readSection()
            if ch == "-":
                if self.reader.peekMulti(3) == "---":
                    return self._readMetaBoundary()
            if ch == "/":
                if self.reader.peekMulti(2) == "//":
                    return self._readComment()
                if self.reader.peekMulti(2) == "/*":
                    return self._readMultiLineComment()
        t = self._readText()
        if t['value'].isspace():
            return self.readToken()
        return t

    def _readWhile(self, condition):
        result = ""
        while (not self.reader.isEof()) and condition(self.reader.peekCharacter()):
            result = result + self.reader.readCharacter()
        return result
    
    def _readLineEnd(self):
        self.reader.readCharacter()
        return {
            'type': self.TOKEN_LINE_END,
        }
    
    def _readChord(self):
        # TODO test for actual legal chords
        pos = self.reader.getPos()
        self.reader.readCharacter()
        chord = self._readWhile(lambda x: x != "]")
        self.reader.readCharacter()
        return {
            'type': self.TOKEN_CHORD,
            'value': chord.strip(),
            'pos': pos,
        }
    
    def _readMetaBoundary(self):
        l = self.reader.peekLine()
        if l.strip() != "---":
            return self._readText()
        self._readWhile(not_newline)
        return {
            'type': self.TOKEN_META_BOUNDARY,
        }
    
    def _readMetaLine(self):
        self.reader.readCharacter()
        l = self._readWhile(not_newline)
        parts = l.split(':', 1)
        if len(parts) != 2:
            self.reader.cry("Malformed metadata line: {}".format(l))
        return {
            'type': self.TOKEN_META_LINE,
            'value': parts[1].strip(),
            'name': parts[0].strip(),
        }

    def _readSection(self):
        n = self.reader.readCharacter()
        if n != '#':
            self.reader.cry("expected #, got " + n)
        section = self._readWhile(not_newline)
        return {
            'type': self.TOKEN_SECTION_TITLE,
            'value': section.strip(),
        }

    def _readComment(self):
        self.reader.readCharacter()
        self.reader.readCharacter()
        c = self._readWhile(not_newline)
        return {
            'type': self.TOKEN_COMMENT,
            'value': c.strip(),
        }

    def _readMultiLineComment(self):
        self.reader.readCharacter()
        self.reader.readCharacter()
        c = self._readWhile(lambda x: x != "*")
        star = self.reader.readCharacter()
        while self.reader.peekCharacter() != "/":
            c = c + star + self._readWhile(lambda x: x != "*")
            self.reader.readCharacter()
        self.reader.readCharacter()
        return {
            'type': self.TOKEN_COMMENT,
            'value': c.strip(),
        }

    def _readText(self):
        text = self._readWhile(lambda x: x not in "[\n")
        return {
            'type': self.TOKEN_TEXT,
            'value': text,
        }


chordIndices = {
    'C': 0,
    'D': 2,
    'E': 4,
    'F': 5,
    'G': 7,
    'A': 9,
    'B': 11,
}
sharp = '#'
flat = 'b'
def getScaleIndexFor(chord):
    if len(chord) < 1:
        return None
    chordLetter = chord[0:1]
    index = chordIndices.get(chordLetter, -1)
    if index == -1:
        return None
    if len(chord) < 2:
        return index
    annot = chord[1:2]
    if annot in sharp:
        return (index + 1) % 12
    if annot in flat:
        return (index + 11) % 12
    return index


class Parser:
    LINE_CONTENT_NONE = 0x00
    LINE_CONTENT_CHORDS = 0x01
    LINE_CONTENT_LYRICS = 0x02
    LINE_CONTENT_BOTH = 0x03

    LINE_ITEM_TYPE_CHORD = "chord"
    LINE_ITEM_TYPE_LYRIC = "lyric"
    LINE_TYPE_CHORDS = "chords"
    LINE_TYPE_LYRICS = "lyrics"
    LINE_TYPE_LYRICS_WITH_CHORDS = "lyrics-annotated"
    LINE_TYPE_COMMENT = "comment"
    LINE_TYPE_SECTION = "section"


    def __init__(self, lexer):
        self.lexer = lexer
        self.sectionIndex = 0
        self.pushback = []
    
    def _getToken(self):
        if len(self.pushback) > 0:
            return self.pushback.pop()
        return self.lexer.readToken()

    def _putBackToken(self, token):
        self.pushback.append(token)

    def parseDocument(self):
        self.skipEmptyLines()
        return {
            'metadata': self.parseMetadata(),
            'content': self.parseTabLines(),
        }
    
    def skipEmptyLines(self):
        t = self._getToken()
        while t['type'] == Lexer.TOKEN_LINE_END:
            t = self._getToken()
        self._putBackToken(t)
        return

    
    def parseMetadata(self):
        t = self._getToken()
        if t['type'] != Lexer.TOKEN_META_BOUNDARY:
            self._putBackToken(t)
            return {}
        metadata = {}
        t = self._getToken()
        while t['type'] != Lexer.TOKEN_META_BOUNDARY:
            if t['type'] == Lexer.TOKEN_META_LINE:
                metadata[t['name']] = t['value']
            t = self._getToken()
        return metadata
    
    def parseTabLines(self):
        lines = []
        chordBuffer = []

        nextToken = self._getToken()
        while nextToken != None:
            tType = nextToken['type']
            if tType == Lexer.TOKEN_SECTION_TITLE:
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                lines.append({
                    'type': self.LINE_TYPE_SECTION,
                    'text': nextToken['value'],
                    'index': self.sectionIndex,
                })
                self.sectionIndex = self.sectionIndex + 1
            if tType == Lexer.TOKEN_COMMENT:
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                lines.append({
                    'type': self.LINE_TYPE_COMMENT,
                    'text': nextToken['value'],
                })
            if tType == Lexer.TOKEN_LINE_END:
                # empty line
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []

            line, lineContent = self.parseSongLine(nextToken)

            if lineContent == self.LINE_CONTENT_BOTH:
                # process any previous chord-only lines, then process the current mixed line
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                lines.append(self.processMixed(line))
            if lineContent == self.LINE_CONTENT_CHORDS:
                # process any previous chord-only lines, then buffer the current chord line
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                chordBuffer = line
            if lineContent == self.LINE_CONTENT_LYRICS:
                # if previous chord-only line is on record, process it together with the 
                # current lyric line, otherwise just emit lyrics
                if len(chordBuffer) > 0:
                    lines.append(self.processChordsWithLyrics(chordBuffer, line))
                    chordBuffer = []
                else:
                    lines.append(self.processLyrics(line))
            nextToken = self._getToken()
            if nextToken == None:
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                if len(chordBuffer) > 0:
                    lines.append(self.processChords(chordBuffer))
                    chordBuffer = []
                return lines
            tType = nextToken['type']
        if len(chordBuffer) > 0:
            lines.append(self.processChords(chordBuffer))
            chordBuffer = []
        return lines
    
    def parseSongLine(self, token):
        line = []
        lineContent = self.LINE_CONTENT_NONE
        nextToken = token
        tType = nextToken['type']
        while tType != Lexer.TOKEN_LINE_END:
            if tType == Lexer.TOKEN_CHORD:
                lineContent = lineContent | self.LINE_CONTENT_CHORDS
            if tType == Lexer.TOKEN_TEXT:
                lineContent = lineContent | self.LINE_CONTENT_LYRICS
            line.append(nextToken)
            nextToken = self._getToken()
            tType = nextToken['type'] if nextToken != None else Lexer.TOKEN_LINE_END
        
        return line, lineContent

    
    def processChords(self, chords):
        return {
            'type': self.LINE_TYPE_CHORDS,
            'items': [self.makeChord(chord) for chord in chords],
        }

    def makeChord(self, chordToken):
        # TODO enrich with metadata
        ch = {
            'type': self.LINE_ITEM_TYPE_CHORD,
            'chord': chordToken['value'],
        }
        si = getScaleIndexFor(chordToken['value'])
        if si != None:
            ch['scale_index'] = si
        return ch

    def makeLyric(self, textToken):
        return {
            'type': self.LINE_ITEM_TYPE_LYRIC,
            'line': textToken['value'] if isinstance(textToken, dict) else textToken,
        }

    def processChordsWithLyrics(self, chords, lyrics):
        pos = 0
        items = []
        lyric_line = "".join([l['value'] for l in lyrics])

        for c in chords:
            if c['pos'] <= pos:
                items.append(self.makeChord(c))
            else:
                if c['pos'] > len(lyric_line):
                    if pos < len(lyric_line):
                        items.append(self.makeLyric(lyric_line[pos:] + " " * (c['pos'] - len(lyric_line))))
                        pos = len(lyric_line)
                    else:
                        items.append(self.makeLyric(" " * (c['pos'] - pos)))
                    items.append(self.makeChord(c))
                else:
                    items.append(self.makeLyric(lyric_line[pos:c['pos']]))
                    items.append(self.makeChord(c))
                pos = c['pos']

        if pos < len(lyric_line):
            items.append(self.makeLyric(lyric_line[pos:]))
        return {
            'type': self.LINE_TYPE_LYRICS_WITH_CHORDS,
            'items': items,
        }

    def processMixed(self, mixed):
        return {
            'type': self.LINE_TYPE_LYRICS_WITH_CHORDS,
            'items': [self.makeChord(i) if i['type'] == Lexer.TOKEN_CHORD else self.makeLyric(i) for i in mixed],
        }

    def processLyrics(self, lyrics):
        return {
            'type': self.LINE_TYPE_LYRICS,
            'items': [self.makeLyric(l) for l in lyrics],
        }

class HtmlTransformer:
    def __init__(self, output):
        self.output = output
    
    def transform(self, ast):
        if 'metadata' in ast:
            self.transformMeta(ast['metadata'])
        if 'content' in ast:
            self.transformContent(ast['content'])
    
    def transformMeta(self, meta):
        if 'title' in meta:
            print("<h1>{}</h1>".format(meta['title']))
    
    def transformContent(self, content):
        for line in content:
            if line['type'] == 'lyrics':
                self.transformLyricLine(line['items'])
            if line['type'] == 'lyrics-annotated':
                self.transformAnnotatedLine(line['items'])
            if line['type'] == 'chords':
                self.transformChordsLine(line['items'])
            if line['type'] == 'section':
                self.transformSectionTitle(line['text'])
            if line['type'] == 'comment':
                self.transformComment(line['text'])
    
    def transformLyricLine(self, line):
        fullLine = "".join([item['line'] for item in line])
        print("<p class=\"lyrics\">{}</p>".format(fullLine), self.output)

    def transformSectionTitle(self, title):
        print("<h2>{}</h2>".format(title), self.output)

    def transformComment(self, text):
        print("<p class=\"comment\">{}</p>".format(text.replace("\n", "</br>")), self,output)

    def transformChordsLine(self, line):
        renderedLine = ""
        for chord in line:
            renderedLine = renderedLine + self.formatChord(chord)
        print("<p class=\"chords\">{}</p>".format(renderedLine), self.output)

    def transformAnnotatedLine(self, line):
        renderedLine = ""
        for part in line:
            if 'line' in part:
                renderedLine = renderedLine + part['line']
            if 'chord' in part:
                renderedLine = renderedLine + self.formatChord(part, 'sup')
        print("<p class=\"annotated\">{}</p>".format(renderedLine), self.output)
    
    def formatChord(self, chord, tag='span'):
        return "<{} class=\"chord\">{}</{}>".format(tag, chord['chord'], tag)


class JsonTransformer:
    def __init__(self, output):
        self.output = output
    
    def transform(self, ast):
        return json.dump(ast, self.output)

if __name__ == '__main__':
    from optparse import OptionParser
    parser = OptionParser()
    parser.add_option('-f', '--file', dest='file', type='string',
                      help="Path of tabdown file")
    parser.add_option('-o', '--output', dest='output', type='string', default='html',
                      help="Output format - 'html' or 'json'")
    (opts, args) = parser.parse_args()

    with open(opts.file) as tdfile:
        reader = Reader(tdfile)
        lexie = Lexer(reader)
        parser = Parser(lexie)
        renderer = HtmlTransformer(sys.stdout) if opts.output == "html" else JsonTransformer(sys.stdout)
        renderer.transform(parser.parseDocument())
