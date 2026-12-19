import io, zipfile, re, posixpath
from xml.etree import ElementTree as ET

def read_rows(raw):
    ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 100_000_000:
            raise ValueError("Expanded workbook too large")
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            strings=["".join(t.text or "" for t in si.findall(".//s:t",ns)) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        book=ET.fromstring(z.read("xl/workbook.xml"))
        sheet=book.find("s:sheets/s:sheet",ns)
        rid=sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        rels=ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target=next(r.attrib["Target"] for r in rels if r.attrib["Id"]==rid)
        path=target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl",target))
        root=ET.fromstring(z.read(path))
        for row in root.findall(".//s:sheetData/s:row",ns):
            values=[]
            for c in row:
                letters=re.match(r"[A-Z]+",c.attrib["r"]).group()
                i=0
                for letter in letters:i=i*26+ord(letter)-64
                if i>512:raise ValueError("Too many columns")
                while len(values)<i:values.append("")
                v=c.find("s:v",ns)
                if c.attrib.get("t")=="inlineStr":value="".join(t.text or "" for t in c.findall(".//s:t",ns))
                elif v is None:value=""
                elif c.attrib.get("t")=="s":value=strings[int(v.text)]
                else:value=v.text or ""
                values[i-1]=value
            yield values
