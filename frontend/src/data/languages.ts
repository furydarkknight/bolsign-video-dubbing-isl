import { LanguageOption } from '../types';

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: 'en-IN', name: 'English (India)', nativeName: 'English', region: 'Pan-India' },
  { code: 'hi-IN', name: 'Hindi', nativeName: 'हिन्दी', region: 'North & Central' },
  { code: 'bn-IN', name: 'Bengali', nativeName: 'বাংলা', region: 'West Bengal' },
  { code: 'ta-IN', name: 'Tamil', nativeName: 'தமிழ்', region: 'Tamil Nadu' },
  { code: 'te-IN', name: 'Telugu', nativeName: 'తెలుగు', region: 'Andhra & Telangana' },
  { code: 'mr-IN', name: 'Marathi', nativeName: 'मराठी', region: 'Maharashtra' },
  { code: 'gu-IN', name: 'Gujarati', nativeName: 'ગુજરાતી', region: 'Gujarat' },
  { code: 'kn-IN', name: 'Kannada', nativeName: 'ಕನ್ನಡ', region: 'Karnataka' },
  { code: 'ml-IN', name: 'Malayalam', nativeName: 'മലയാളം', region: 'Kerala' },
  { code: 'pa-IN', name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', region: 'Punjab' },
  { code: 'od-IN', name: 'Odia', nativeName: 'ଓଡ଼ିଆ', region: 'Odisha' },
];

export const getLanguageByCode = (code: string) =>
  SUPPORTED_LANGUAGES.find((l) => l.code === code) ?? SUPPORTED_LANGUAGES[0];
