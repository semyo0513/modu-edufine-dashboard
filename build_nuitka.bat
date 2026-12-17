@echo off
chcp 65001 >nul
echo ============================================================
echo   모두의 에듀파인 & 나이스 스마트 대시보드
echo   Nuitka C/C++ 네이티브 기계어 컴파일 빌더
echo   (코드 도용 방지 / 리버스 엔지니어링 원천 차단)
echo ============================================================
echo.

set PYTHON_EXE=C:\miniforge3\python.exe
if not exist "%PYTHON_EXE%" (
    set PYTHON_EXE=python
)

echo [1/3] Nuitka 및 의존성 컴파일러 확인 중...
"%PYTHON_EXE%" -m pip install nuitka zstandard ordered-set

echo.
echo [2/3] C/C++ 네이티브 바이너리 컴파일 시작 (수 분 소요)...
"%PYTHON_EXE%" -m nuitka ^
    --standalone ^
    --onefile ^
    --enable-plugin=tk-inter ^
    --include-data-dir=templates=templates ^
    --include-data-dir=automation_scripts=automation_scripts ^
    --include-data-dir=webview_lib=webview_lib ^
    --windows-console-mode=disable ^
    --company-name="창순기획 Co." ^
    --product-name="모두의 에듀파인 스마트 대시보드" ^
    --file-version="3.5.0.0" ^
    --product-version="3.5.0.0" ^
    --output-filename=모두의에듀파인_스마트대시보드.exe ^
    --output-dir=build_nuitka ^
    main.py

echo.
echo [3/3] 컴파일 완료!
echo 생성된 파일: build_nuitka\모두의에듀파인_스마트대시보드.exe
echo.
pause
