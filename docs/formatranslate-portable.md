# FormaTranslate Portable dla Windows x64

Workflow **FormaTranslate Portable** przygotowuje paczkę z binariami FormaTranslate v0.17.0, lokalnym OCR, BabelDOC, Ollamą i modelem TranslateGemma 4B Q4_K_M. Bieżący workflow kompiluje aplikację desktopową z tagu v0.17.0, launcher i adapter protokołu. Gotowe, zweryfikowane sumą SHA-256 środowisko BabelDOC i OCR pochodzi z wydania Windows upstream oznaczonego jako kandydat.

## Uruchomienie paczki

1. Pobierz artefakt **FormaTranslate-Portable-4B-Windows-x64** z zakończonego przebiegu Actions i rozpakuj pobrany plik.
2. Rozpakuj znajdujący się w nim plik `FormaTranslate-Portable-4B-Windows-x64.zip` do folderu z prawem zapisu.
3. Uruchom `FormaTranslate.exe`. Launcher uruchamia lokalne API, ładuje model i otwiera okno FormaTranslate.
4. Wybierz język źródłowy i docelowy. W przypadku PDF należy jawnie wskazać język źródłowy.

Dane aplikacji i pamięć podręczna znajdują się w podfolderze `data`. Do przeniesienia aplikacji skopiuj cały folder po zamknięciu programu. Na urządzeniu docelowym nie trzeba pobierać modelu, instalować Pythona ani konfigurować adresu API.

## Weryfikacja

Workflow uruchamia testy krótkiego tekstu w kierunkach EN→PL, DE→PL, PL→EN i PL→DE oraz próby z syntetycznym dokumentem wielostronicowym, wektorowym rysunkiem PDF i obrazowym skanem PDF. Kontrole obejmują wartości techniczne, wybrane cechy wyniku OCR i podstawową geometrię stron. Wyniki konkretnych przebiegów są w logach Actions. Wczesne artefakty mogą pochodzić z iteracji sprawdzających wyłącznie krótki tekst.

Testy odbywają się na hostowanym Windows Server 2022. Testy na czystym Windows 10/11, na koncie standardowym i na konkretnych GPU wymagają odrębnych maszyn. Wynik automatycznych kontroli struktury i liczb nie ocenia znaczenia wszystkich przełożonych poleceń. W przykładowym poleceniu wymiany pompy model błędnie użył odpowiednika „wskaż” w dwóch kierunkach tłumaczenia.

Informacje licencyjne FormaTranslate pochodzą z pakietu upstream. Folder `notices` zawiera informacje o dodatkowym silniku, modelu i materiałach źródłowych.
