# Heuristic_Rule_Extractor
Repository for source code and dataFiles that support the TFM titled: 

**"Destilación del Conocimiento Latente de Ajedrez en LLM’s: Síntesis Inductiva de Heurísticas Posicionales usando Prompting Estructurado"**

**(Author: Francesc Poveda Ubach)**

Folder Structure:

- data. Contains:
    * Configurations
    * Rule Definitions
    * Datasets
    * Prompt Examples
 
- src. Contains:
  - Python Scripts
    - Extraction
      * python scripts used in the Extraction Process
    - Statistics
      * python scripts and jupyter notebooks used to
         - convert dump files into parquet, csv or load them into dataframes
         - Run Statistical Analysis on the loaded data
    * Source Files for Functions
    * IBoardQuery interface

- results. Contains:
   - Puzzle_Test: csv files with the search results for each puzzle.
   - Quiet_Positions_Test
   - Texel Tuner. json files with weitghts and metadata
   - Validation. Auxiliary files: binaries are too large (>25MB) for this folder
