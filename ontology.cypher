MATCH (v)-[rel]->(e)
WHERE last(split(type(rel),'__')) = 'versionOf'
OPTIONAL MATCH (v)-[dr]->(r)
WHERE last(split(type(dr),'__')) = 'derivedFromRecord'
OPTIONAL MATCH (r)-[sr]->(doc)
WHERE last(split(type(sr),'__')) = 'source'
OPTIONAL MATCH (v)-[hc]->(c)
WHERE last(split(type(hc),'__')) = 'hasHIRACategory'
OPTIONAL MATCH path=(c)-[*0..8]->(ancestor)
WHERE all(edge IN relationships(path) WHERE last(split(type(edge),'__'))='broader')
RETURN properties(v) AS version, properties(e) AS entry, properties(r) AS record,
 properties(doc) AS document, [n IN nodes(path) | properties(n)] AS categories
