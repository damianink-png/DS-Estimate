# DS Lingua

Lokalny tłumacz dokumentacji technicznej dla Windows x64. Rozpakuj cały folder
i uruchom DS-Lingua.exe. Numer wersji jest widoczny w tytule okna. Kompletna paczka uruchamia własną Ollamę i dołączony
TranslateGemma 4B Q4_K_M. Wersja z kodu może korzystać z lokalnej Ollamy na porcie 11434.

## Tłumaczenie i kontrola

- Przeciągnij PDF, TXT, DOCX lub XLSX z Eksploratora do okna albo użyj **Dodaj pliki…**.
  Wybierz dokument, ustaw języki i kliknij **Tłumacz**. Pasek pokazuje postęp
  bieżącego etapu, a kolejne fragmenty przekładu pojawiają się w trakcie pracy.
  Status końcowy podaje liczbę fragmentów z tłumaczeniem i sygnalizuje braki.
  Tryb **Dokładny** może ponowić podejrzany fragment. Tryb **Szybki** wykonuje
  kontrolę liczb i terminów oraz pomija te ponowienia. Obydwa odzyskują
  fragmenty po błędach silnika. Paczka przetwarza dwa fragmenty równolegle,
  jeśli przed uruchomieniem silnika ma co najmniej 6 GiB wolnej pamięci RAM
  i co najmniej dwa logiczne procesory.
  Paczka zawiera dane
  OCR dla polskiego, angielskiego i niemieckiego. OCR obejmuje strony bez
  warstwy tekstowej. Tekst z OCR jest oznaczony do sprawdzenia z obrazem.
  Włącz **Rysunek techniczny** dla arkuszy z rozproszonymi opisami. Tryb
  stosuje kolejność elementów warstwy tekstowej i krótsze fragmenty.
  Napisy o obrocie 90°, 180° i 270° są odczytywane również w trybie zwykłym.
- Fragmenty oznaczone **!** wymagają uwagi. Kontrola sprawdza oznaczenia,
  wybrane jednostki, wartości liczbowe i wybrane sygnały zmiany sensu
  polecenia. Kontrola uwzględnia m.in. mile powłoki, cale, moment w ft-lbs
  i wybrane oznaczenia przygotowania powierzchni. Brak uwag nie jest
  potwierdzeniem poprawności merytorycznej. Jeśli model nie przetworzy
  fragmentu, aplikacja oznaczy brak i zachowa pozostałe wyniki.
- Wybierz **Popraw fragment**, by zapisać poprawkę. **Zatwierdź i zapamiętaj**
  zapisuje tłumaczenie dla identycznego fragmentu i tej samej pary językowej.
  Zatwierdzone pozycje i pamięć automatyczna są zapisane lokalnie w data.
  Pamięć automatyczna zachowuje wynik wraz z uwagami i używa go ponownie
  dla tego samego tekstu, modelu, języków, słownika i trybu. Wyłącz
  **Korzystaj z pamięci** w **Opcjach**, aby przeliczyć wyniki automatyczne.
- **Importuj słownik CSV** wczytuje plik UTF-8 z kolumnami
  source_language,target_language,source,target. Przykład jest w
  glossary-example.csv. Wpis obejmujący cały fragment ma pierwszeństwo
  przed odpowiedzią modelu. Dla terminów wewnątrz fragmentu program
  sprawdza preferowaną formę. Odmienione formy mogą wymagać oceny ręcznej.
- **Eksport** zapisuje TXT, przeszukiwalny PDF z tekstem ułożonym od nowa
  lub raport CSV z oryginałem, tłumaczeniem i uwagami.
  Dla DOCX/XLSX możesz zapisać kopię w formacie oryginalnym. Program tłumaczy
  proste akapity (również w tabelach) oraz komórki tekstowe. Zachowuje formuły,
  liczby, style i pozostałe części oryginalnego pliku. Złożone elementy, w tym
  akapity o mieszanym formatowaniu, pola i komórki z tekstem formatowanym,
  są pomijane. Eksport PDF nie odwzorowuje graficznej makiety oryginału.

Gemma is provided under and subject to the Gemma Terms of Use found at ai.google.dev/gemma/terms.
