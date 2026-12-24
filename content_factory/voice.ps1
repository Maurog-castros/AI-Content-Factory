# Voz local de Windows. Lee un JSON con textos y escribe un WAV por texto y los tiempos de cada palabra.
# A 16 kHz los tiempos de Windows coinciden con el audio; con otra frecuencia salen desplazados.
param([string]$In, [string]$Out, [string]$Language, [string]$Voice, [int]$Rate)
$ErrorActionPreference = 'Stop'
Add-Type -ReferencedAssemblies System.Speech -TypeDefinition @'
using System; using System.Collections.Generic; using System.Globalization; using System.Speech.AudioFormat; using System.Speech.Synthesis;
public static class LocalVoice {
  public static string Find(string language, string name) {
    using (var v = new SpeechSynthesizer())
      foreach (var i in v.GetInstalledVoices())
        if (i.Enabled && (name != "" ? i.VoiceInfo.Name == name : i.VoiceInfo.Culture.TwoLetterISOLanguageName == language)) return i.VoiceInfo.Name;
    return null;
  }
  public static string Speak(string text, string wav, string voice, int rate) {
    var words = new List<string>();
    using (var v = new SpeechSynthesizer()) {
      v.SelectVoice(voice); v.Rate = rate;
      v.SetOutputToWaveFile(wav, new SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono));
      v.SpeakProgress += (s, e) => words.Add(string.Format(CultureInfo.InvariantCulture, "[{0},{1:F3}]", e.CharacterPosition, e.AudioPosition.TotalSeconds));
      v.Speak(text); v.SetOutputToNull();
    }
    return "[" + string.Join(",", words) + "]";
  }
}
'@
$name = [LocalVoice]::Find($Language, $Voice)
if (-not $name) { [Console]::Error.WriteLine("NO_VOICE"); exit 3 }
$texts = Get-Content $In -Raw -Encoding UTF8 | ConvertFrom-Json
$i = 0
$words = foreach ($text in $texts) { $i++; [LocalVoice]::Speak($text, (Join-Path $Out "$i.wav"), $name, $Rate) }
[IO.File]::WriteAllText((Join-Path $Out 'words.json'), '{"voice":' + (ConvertTo-Json $name) + ',"words":[' + ($words -join ',') + ']}')
