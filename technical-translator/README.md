# DS Lingua

Lokalny tłumacz dokumentacji technicznej dla Windows x64. Rozpakuj cały folder
i uruchom DS-Lingua.exe. Kompletna paczka uruchamia własną Ollamę i dołączony
TranslateGemma 4B Q4_K_M. Wersja z kodu może korzystać z lokalnej Ollamy na porcie 11434.

## Tłumaczenie i kontrola

- Dodaj PDF lub TXT, wybierz języki i kliknij **Tłumacz**. Paczka zawiera dane
  OCR dla polskiego, angielskiego i niemieckiego. OCR obejmuje strony bez
  warstwy tekstowej.
- Fragmenty oznaczone **!** wymagają uwagi. Kontrola sprawdza oznaczenia,
  wybrane jednostki, wartości liczbowe i wybrane sygnały zmiany sensu
  polecenia. Brak uwag nie jest potwierdzeniem poprawności merytorycznej.
- Wybierz **Popraw fragment**, by zapisać poprawkę. **Zatwierdź i zapamiętaj**
  zapisuje tłumaczenie dla identycznego fragmentu i tej samej pary językowej.
  Zatwierdzone pozycje i pamięć automatyczna są zapisane lokalnie w data.
- **Importuj słownik CSV** wczytuje plik UTF-8 z kolumnami
  source_language,target_language,source,target. Przykład jest w
  glossary-example.csv. Wpis obejmujący cały fragment ma pierwszeństwo
  przed odpowiedzią modelu. Dla terminów wewnątrz fragmentu program
  sprawdza preferowaną formę. Odmienione formy mogą wymagać oceny ręcznej.
- **Eksport** zapisuje TXT, przeszukiwalny PDF z tekstem ułożonym od nowa
  lub raport CSV z oryginałem, tłumaczeniem i uwagami.
  Odtworzenie układu źródłowego PDF oraz obsługa DOCX/XLSX wykraczają poza
  zakres tego wydania.

Gemma is provided under and subject to the Gemma Terms of Use found at ai.google.dev/gemma/terms.
