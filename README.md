# Table Setter
A Platform Plugin for "fixing up" HTML Table Chunks by projecting header information into all applicable chunks.

The project is a simple JSON-to-JSON Platform plugin.
It modifies `metadata.text_as_html` of TableChunk elements.
It injects "missing" table header information if such information can be discovered in _other_ TableChunk elements.
It uses simple heuristics to find and apply this information.

The intended use is downstream of a Chunker when the files often have large tables. It can 
sometimes be observed that header information is only available in the first chunk, but you
may want it in every chunk from the same table.

Project initially vibe-coded from prompt in prompts/main.md