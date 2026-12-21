taskkill /IM FramePulseAgent.exe /F 2>nul 
cd /d "E:\Kodovani\f\pc-agent" 
.venv\Scripts\python.exe -m unittest discover -s tests -t . -v 
.venv\Scripts\python.exe -m compileall -q framepulse_agent tests 
cd /d "E:\Kodovani\f" 
call build_agent.bat 
start "" "E:\Kodovani\f\pc-agent\dist\FramePulseAgent.exe"
