This folder contains a collection of non-source-code files (data files) related to the project 
"Destilación del Conocimiento Latente de Ajedrez en LLM’s: Síntesis Inductiva de Heurísticas Posicionales usando Prompting Estructurado":

* rules_unified.json contains the conventions and the list of rule objects.
* Prompt_Example.txt is literally one of the prompts sent to the extraction LLM for the "Main extraction" (where all the rules are converted to C# code)
* Prompt_FEN_Change_Request.txt is one of the prompts sent to the extraction LLM to review "Test FENs that did not produce the expected results"

It also contains two folders with:
- weights for each one of the phases. Each file contains the relevant weights indexed by the function's ingress in AllRules.
- rules. Specific files/info regarding Rules.


