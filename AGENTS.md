** Organize folder like this **
work - work folder
    glossary - contains the one or many json files for glossary    
    input - 
docs - documents
tools - any tools 
pipelines - translation pipelines

** MAIN OBJECTIVE **
This is a project to test the translation capability of AI models
** HOW **
The test is in input folder
AI models will translate one time without using any pipeline and one time with pipeline inside pipelines folder, 
AI will be assisted by glossary file in work/glossary folder and can access internet for research
The result will be saved in work/output/<model name>
Comparison between AI model will be saved in work/comparison/ in html format, non-pipeline and pipeline comparison will have separated html files with original language in one column and each model translation in separate column
