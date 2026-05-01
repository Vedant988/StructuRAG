content = open('structurag/rag/ingestion.py', 'rb').read().decode('utf-8')

# Remove the blocks_meta build + old Document() call, replace with slim version
import re

pattern = r'        # Serialise all block bboxes for traceability\r\n.*?        \)'
replacement = (
    '        # Store only compact metadata per node.\r\n'
    '        # Pinecone enforces a 40960-byte limit per vector metadata;\r\n'
    '        # the full blocks JSON blob exceeds this on dense pages.\r\n'
    '        doc = Document(\r\n'
    '            text=text,\r\n'
    '            metadata={\r\n'
    '                "source": str(result.source_path)[-200:],\r\n'
    '                "page": page_idx,\r\n'
    '            },\r\n'
    '        )'
)

new_content, n = re.subn(pattern, replacement, content, flags=re.DOTALL)
if n:
    open('structurag/rag/ingestion.py', 'wb').write(new_content.encode('utf-8'))
    print(f'SUCCESS: replaced {n} occurrence(s)')
else:
    print('PATTERN NOT MATCHED')
    print(repr(content[4100:4500]))
