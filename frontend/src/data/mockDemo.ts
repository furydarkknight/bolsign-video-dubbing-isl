import { CoverageStats, DubJob, LanguageCode, PipelineStepState, TranscriptSegment, WordToken } from '../types';
import { classifyWord } from './islLexicon';

export interface RawSegment {
  id: string;
  start: number;
  end: number;
  sourceText: string;
  translations: Partial<Record<LanguageCode, string>>;
  confidence: number;
}

export const SAMPLE_LECTURE_SEGMENTS: RawSegment[] = [
  {
    id: 'seg-1',
    start: 0,
    end: 5.8,
    sourceText: 'Hello and welcome. Today we learn how an array stores numbers in memory.',
    translations: {
      'en-IN': 'Hello and welcome. Today we learn how an array stores numbers in memory.',
      'hi-IN': 'नमस्ते और स्वागत है। आज हम सीखेंगे कि एक array memory में numbers कैसे store करता है।',
      'bn-IN': 'নমস্কার এবং স্বাগতম। আজ আমরা শিখব কীভাবে একটি array memory-তে number রাখে।',
      'ta-IN': 'வணக்கம் மற்றும் வரவேற்பு. இன்று ஒரு array memory-இல் numbers எப்படி store செய்கிறது என்பதை கற்போம்.',
      'te-IN': 'నమస్కారం మరియు స్వాగతం. ఈరోజు array memoryలో numbersను ఎలా store చేస్తుందో నేర్చుకుందాం.',
      'mr-IN': 'नमस्कार आणि स्वागत आहे. आज आपण array memory मध्ये numbers कसे store करतो ते शिकूया.',
      'gu-IN': 'નમસ્તે અને સ્વાગત છે. આજે આપણે શીખીશું કે array memory માં numbers કેવી રીતે store કરે છે.',
      'kn-IN': 'ನಮಸ್ಕಾರ ಮತ್ತು ಸ್ವಾಗತ. ಇಂದು array memory ನಲ್ಲಿ numbers ಹೇಗೆ store ಮಾಡುತ್ತದೆ ಎಂದು ಕಲಿಯೋಣ.',
      'ml-IN': 'നമസ്കാരം, സ്വാഗതം. ഇന്ന് ഒരു array memory-ൽ numbers എങ്ങനെ store ചെയ്യുന്നു എന്ന് പഠിക്കാം.',
      'pa-IN': 'ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਅਤੇ ਸੁਆਗਤ ਹੈ। ਅੱਜ ਅਸੀਂ ਸਿੱਖਾਂਗੇ ਕਿ array memory ਵਿੱਚ numbers ਕਿਵੇਂ store ਕਰਦਾ ਹੈ।',
      'od-IN': 'ନମସ୍କାର ଏବଂ ସ୍ୱାଗତ। ଆଜି ଆମେ ଶିଖିବା ଏକ array memory ରେ numbers କିପରି store କରେ।',
    },
    confidence: 0.96,
  },
  {
    id: 'seg-2',
    start: 5.8,
    end: 12.2,
    sourceText: 'Think of an array as a line of connected boxes, each with an index starting at zero.',
    translations: {
      'en-IN': 'Think of an array as a line of connected boxes, each with an index starting at zero.',
      'hi-IN': 'एक array को जुड़े हुए box की line की तरह समझिए, जहाँ हर box का index zero से start होता है।',
      'bn-IN': 'একটি array-কে পাশাপাশি যুক্ত box-এর line হিসেবে ভাবুন, যার প্রতিটি index zero থেকে শুরু হয়।',
      'ta-IN': 'ஒரு array-ஐ இணைக்கப்பட்ட box-களின் வரிசையாக நினைத்துப் பாருங்கள்; ஒவ்வொன்றின் index-ம் zero-இல் தொடங்கும்.',
      'te-IN': 'arrayను పక్కపక్కనే ఉన్న boxes వరుసగా భావించండి, ప్రతి దాని index zero వద్ద మొదలవుతుంది.',
      'mr-IN': 'array म्हणजे जोडलेल्या box ची एक line समजा, प्रत्येक box चा index zero पासून सुरू होतो.',
      'gu-IN': 'array ને જોડાયેલા box ની line તરીકે વિચારો, જેનો દરેક index zero થી શરૂ થાય છે.',
      'kn-IN': 'array ಅನ್ನು ಜೋಡಿಸಿದ box ಗಳ line ಎಂದು ಊಹಿಸಿ, ಪ್ರತಿಯೊಂದರ index zero ಇಂದ ಪ್ರಾರಂಭವಾಗುತ್ತದೆ.',
      'ml-IN': 'ഒരു array-നെ ചേർത്തുവെച്ച box-കളുടെ line ആയി കാണുക, ഓരോന്നിന്റെയും index zero മുതൽ തുടങ്ങുന്നു.',
      'pa-IN': 'ਇੱਕ array ਨੂੰ ਜੁੜੇ ਹੋਏ box ਦੀ line ਵਾਂਗ ਸਮਝੋ, ਹਰ ਇੱਕ ਦਾ index zero ਤੋਂ ਸ਼ੁਰੂ ਹੁੰਦਾ ਹੈ।',
      'od-IN': 'ଏକ array କୁ ଯୋଡ଼ି ହୋଇଥିବା box ର line ଭାବରେ ଭାବନ୍ତୁ, ଯାହାର ପ୍ରତି index zero ରୁ ଆରମ୍ଭ ହୁଏ।',
    },
    confidence: 0.94,
  },
  {
    id: 'seg-3',
    start: 12.2,
    end: 18.8,
    sourceText: 'A pointer holds the memory address of the first value so our code can read data fast.',
    translations: {
      'en-IN': 'A pointer holds the memory address of the first value so our code can read data fast.',
      'hi-IN': 'एक pointer पहले value का memory address रखता है ताकि हमारा code data को fast read कर सके।',
      'bn-IN': 'একটি pointer প্রথম value-এর memory address ধরে রাখে যাতে আমাদের code দ্রুত data read করতে পারে।',
      'ta-IN': 'ஒரு pointer முதல் value-இன் memory address-ஐ வைத்திருக்கும்; அதனால் நம் code data-ஐ வேகமாக read செய்யும்.',
      'te-IN': 'pointer మొదటి value యొక్క memory addressను ఉంచుతుంది, అందువల్ల మన code dataను వేగంగా read చేస్తుంది.',
      'mr-IN': 'एक pointer पहिल्या value चा memory address ठेवतो ज्यामुळे आपला code data fast read करतो.',
      'gu-IN': 'એક pointer પ્રથમ value નું memory address રાખે છે જેથી આપણો code data ઝડપથી read કરી શકે.',
      'kn-IN': 'ಒಂದು pointer ಮೊದಲ value ನ memory address ಹಿಡಿದಿರುತ್ತದೆ, ಇದರಿಂದ ನಮ್ಮ code data ವೇಗವಾಗಿ read ಮಾಡುತ್ತದೆ.',
      'ml-IN': 'ഒരു pointer ആദ്യ value-ന്റെ memory address സൂക്ഷിക്കുന്നു, അതിനാൽ code-ന് data വേഗത്തിൽ read ചെയ്യാം.',
      'pa-IN': 'ਇੱਕ pointer ਪਹਿਲੀ value ਦਾ memory address ਰੱਖਦਾ ਹੈ ਤਾਂ ਜੋ ਸਾਡਾ code data ਤੇਜ਼ੀ ਨਾਲ read ਕਰ ਸਕੇ।',
      'od-IN': 'ଏକ pointer ପ୍ରଥମ value ର memory address ରଖେ ଯାହାଦ୍ୱାରା ଆମ code data କୁ ଶୀଘ୍ର read କରେ।',
    },
    confidence: 0.92,
  },
  {
    id: 'seg-4',
    start: 18.8,
    end: 25.0,
    sourceText: 'When we use a loop, we visit every element step by step and check the condition.',
    translations: {
      'en-IN': 'When we use a loop, we visit every element step by step and check the condition.',
      'hi-IN': 'जब हम loop का उपयोग करते हैं, तो हम step by step हर element को check करते हैं और condition देखते हैं।',
      'bn-IN': 'আমরা যখন loop ব্যবহার করি, তখন step by step প্রতিটি element ঘুরে condition check করি।',
      'ta-IN': 'நாம் loop பயன்படுத்தும்போது, step by step ஒவ்வொரு element-ஐயும் பார்த்து condition-ஐ check செய்கிறோம்.',
      'te-IN': 'మనం loop ఉపయోగించినప్పుడు, step by step ప్రతి element వద్దకు వెళ్లి conditionను check చేస్తాము.',
      'mr-IN': 'जेव्हा आपण loop वापरतो, तेव्हा step by step प्रत्येक element पाहतो आणि condition check करतो.',
      'gu-IN': 'જ્યારે આપણે loop વાપરીએ છીએ, ત્યારે step by step દરેક element જોઈને condition check કરીએ છીએ.',
      'kn-IN': 'ನಾವು loop ಬಳಸಿದಾಗ, step by step ಪ್ರತಿಯೊಂದು element ನೋಡಿ condition check ಮಾಡುತ್ತೇವೆ.',
      'ml-IN': 'നമ്മൾ loop ഉപയോഗിക്കുമ്പോൾ step by step ഓരോ element-ഉം കണ്ട് condition check ചെയ്യുന്നു.',
      'pa-IN': 'ਜਦੋਂ ਅਸੀਂ loop ਵਰਤਦੇ ਹਾਂ, ਅਸੀਂ step by step ਹਰ element ਵੇਖਦੇ ਹਾਂ ਅਤੇ condition check ਕਰਦੇ ਹਾਂ।',
      'od-IN': 'ଯେତେବେଳେ ଆମେ loop ବ୍ୟବହାର କରୁ, ଆମେ step by step ପ୍ରତି element ଦେଖି condition check କରୁ।',
    },
    confidence: 0.95,
  },
  {
    id: 'seg-5',
    start: 25.0,
    end: 31.4,
    sourceText: 'Finally, a function can return the sum as our result. Simple, clean, and easy to test.',
    translations: {
      'en-IN': 'Finally, a function can return the sum as our result. Simple, clean, and easy to test.',
      'hi-IN': 'अंत में, एक function sum को हमारे result के रूप में return कर सकता है। यह simple है और test करना आसान है।',
      'bn-IN': 'সবশেষে, একটি function আমাদের result হিসেবে sum return করতে পারে। এটি simple এবং test করা সহজ।',
      'ta-IN': 'இறுதியாக, ஒரு function sum-ஐ நம் result ஆக return செய்யும். இது simple மற்றும் test செய்ய எளிது.',
      'te-IN': 'చివరగా, ఒక function sumను మన resultగా return చేస్తుంది. ఇది simple మరియు test చేయడం సులభం.',
      'mr-IN': 'शेवटी, एक function sum हा आपला result म्हणून return करू शकतो. हे simple आणि test करायला सोपे आहे.',
      'gu-IN': 'છેવટે, એક function sum ને આપણા result તરીકે return કરી શકે છે. આ simple અને test કરવું સરળ છે.',
      'kn-IN': 'ಕೊನೆಗೆ, ಒಂದು function sum ಅನ್ನು ನಮ್ಮ result ಆಗಿ return ಮಾಡಬಹುದು. ಇದು simple ಮತ್ತು test ಮಾಡಲು ಸುಲಭ.',
      'ml-IN': 'അവസാനമായി, ഒരു function-ന് sum നമ്മുടെ result ആയി return ചെയ്യാം. ഇത് simple-ഉം test ചെയ്യാൻ എളുപ്പവുമാണ്.',
      'pa-IN': 'ਅੰਤ ਵਿੱਚ, ਇੱਕ function sum ਨੂੰ ਸਾਡੇ result ਵਜੋਂ return ਕਰ ਸਕਦਾ ਹੈ। ਇਹ simple ਅਤੇ test ਕਰਨਾ ਸੌਖਾ ਹੈ।',
      'od-IN': 'ଶେଷରେ, ଏକ function sum କୁ ଆମ result ଭାବେ return କରିପାରେ। ଏହା simple ଏବଂ test କରିବା ସହଜ।',
    },
    confidence: 0.97,
  },
];

export const DEFAULT_PIPELINE_STEPS: PipelineStepState[] = [
  { key: 'extract', label: 'Extract audio', status: 'pending' },
  { key: 'transcribe', label: 'Transcribe', status: 'pending' },
  { key: 'translate', label: 'Translate', status: 'pending' },
  { key: 'voice', label: 'Generate voice', status: 'pending' },
  { key: 'merge', label: 'Merge', status: 'pending' },
  { key: 'signs', label: 'Prepare signs', status: 'pending' },
];

export function tokenizeSegmentWords(
  sourceText: string,
  start: number,
  end: number,
  lockedTerms: string[]
): WordToken[] {
  const lockedSet = new Set(lockedTerms.map((t) => t.trim().toLowerCase()).filter(Boolean));
  const rawWords = sourceText.split(/\s+/).filter(Boolean);
  if (rawWords.length === 0) return [];
  const step = (end - start) / rawWords.length;

  return rawWords.map((word, idx) => {
    const cls = classifyWord(word);
    return {
      word,
      normalized: cls.normalized,
      start: Number((start + idx * step).toFixed(2)),
      end: Number((start + (idx + 1) * step).toFixed(2)),
      status: cls.status,
      locked: lockedSet.has(cls.normalized),
      gloss: cls.gloss,
    };
  });
}

export function computeCoverage(segments: TranscriptSegment[]): CoverageStats {
  let signed = 0;
  let fingerspelled = 0;
  let skipped = 0;
  let unsupported = 0;

  for (const seg of segments) {
    for (const w of seg.words) {
      if (w.status === 'signed') signed += 1;
      else if (w.status === 'fingerspelled') fingerspelled += 1;
      else if (w.status === 'unsupported') unsupported += 1;
      else skipped += 1;
    }
  }

  const totalCount = signed + fingerspelled + skipped + unsupported;
  const total = Math.max(totalCount, 1);
  const islSupported = unsupported === 0;
  return {
    total: totalCount,
    signed,
    fingerspelled,
    skipped,
    unsupported,
    signedPct: Math.round((signed / total) * 100),
    fingerspelledPct: Math.round((fingerspelled / total) * 100),
    skippedPct: Math.round((skipped / total) * 100),
    unsupportedPct: Math.round((unsupported / total) * 100),
    islSupported,
    islNotice: islSupported
      ? undefined
      : 'ISL vocabulary lookup currently supports English (Latin) source text only. Non-Latin words are marked unsupported rather than skipped.',
  };
}

export function buildMockSegments(
  targetLang: LanguageCode,
  lockedTerms: string[],
  rawSource: RawSegment[] = SAMPLE_LECTURE_SEGMENTS
): TranscriptSegment[] {
  return rawSource.map((seg) => ({
    id: seg.id,
    start: seg.start,
    end: seg.end,
    sourceText: seg.sourceText,
    translatedText: seg.translations[targetLang] ?? seg.sourceText,
    words: tokenizeSegmentWords(seg.sourceText, seg.start, seg.end, lockedTerms),
    confidence: seg.confidence,
  }));
}

export function createInitialDemoJob(targetLang: LanguageCode = 'hi-IN'): DubJob {
  const lockedTerms = ['array', 'pointer', 'loop', 'function'];
  const segments = buildMockSegments(targetLang, lockedTerms);
  return {
    id: 'demo-arrays-pointers',
    title: 'Intro to Arrays, Pointers & Loops',
    filename: 'cs101-arrays-pointers.mp4',
    duration: 31.4,
    sourceLang: 'en-IN',
    targetLang,
    mockMode: true,
    status: 'ready',
    steps: DEFAULT_PIPELINE_STEPS.map((s) => ({ ...s, status: 'done' })),
    segments,
    lockedTerms,
    coverage: computeCoverage(segments),
    createdAt: new Date().toISOString(),
    notice: 'Running in MOCK_MODE with built-in sample lecture data. No paid API calls were made.',
  };
}
