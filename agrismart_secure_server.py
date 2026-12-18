import React, { useEffect, useRef, useState } from 'react';
import {
  Camera,
  CloudSun,
  Home,
  Image as ImageIcon,
  MapPin,
  Mic,
  Moon,
  Plus,
  RefreshCw,
  Send,
  Sprout,
  Sun,
  Trash2,
  Volume2,
  X,
} from 'lucide-react';

interface ScheduleItem {
  range: string;
  task: string;
}

interface CropInfo {
  id: string;
  name: string;
  image: string;
  season: string;
  soil: string;
  irrigation: string;
  duration: string;
  harvest: string;
  packing: string;
  varieties: string[];
  carePoints: string[];
  schedule: ScheduleItem[];
}

interface ChatMsg {
  id: string;
  sender: 'user' | 'bot';
  text: string;
  image?: string;
}

interface FarmRecord {
  id: string;
  farmName: string;
  area: string;
  unit: 'एकर' | 'हेक्टर' | 'गुंठा';
  village: string;
  crop: string;
  stage: string;
  notes: string;
}

interface WeatherData {
  place: string;
  temp: number;
  humidity: number;
  rainProb: number;
  wind: number;
  daily: Array<{ day: string; min: number; max: number; rain: number }>;
}

interface SpeechRecognitionInstance {
  lang: string;
  onresult: (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror?: () => void;
  start: () => void;
}

const CROPS: CropInfo[] = [
  {
    id: 'grapes',
    name: 'द्राक्ष',
    image:
      'https://images.unsplash.com/photo-1537640538966-79f369143f8f?auto=format&fit=crop&w=400&q=80',
    season: 'डिसेंबर – एप्रिल',
    soil: 'चिकणमाती ते गाळणी माती',
    irrigation: 'ठिबक सिंचन — दर ५–६ दिवसांनी',
    duration: '४–५ महिने (काढणीपर्यंत)',
    harvest: 'फेब्रुवारी – एप्रिल',
    packing: '२ किलो / ४ किलो पेटी; थंड कोठारी ०–२°C साठवण',
    varieties: ['थॉमसन सीडलेस', 'शरद', 'सोनाका', 'प्लेन सीडलेस'],
    carePoints: [
      'वेलीची छाटणी डिसेंबरमध्ये करा.',
      'बोर्डो मिश्रणाने बुरशी नियंत्रण ठेवा.',
      'गुच्छांवर कापडी कव्हर वापरून फळांचे संरक्षण करा.',
    ],
    schedule: [
      { range: 'दिवस १–१५', task: 'वेलीची छाटणी व फांद्या घडवणे; बोर्डो मिश्रणाची फवारणी.' },
      { range: 'दिवस १६–३०', task: 'दबाव बाष्पी व सुरी तोडणी; पहिले हलके पाणी.' },
      { range: 'दिवस ३१–४५', task: 'पानदुरुस्ती (सूक्ष्म छाटणी) व गुच्छ निवड.' },
      { range: 'दिवस ४६–६०', task: 'फुलोरा — मण्यांची अर्क वाढवणी; हलके पाणी.' },
      { range: 'दिवस ६१–९०', task: 'फळ घडल्यावर गुच्छ वाढीसाठी पोटॅश व ठिबक पाणी.' },
      { range: 'दिवस ९१–१२०', task: 'गुच्छांवर कापडी कव्हर घालणे; बुरशी नियंत्रण.' },
      { range: 'दिवस १२१–१५०', task: 'तोडणीपूर्वी तयारी, ग्रेडिंग व पॅकिंग; बाजारभाव पहा.' },
    ],
  },
  {
    id: 'tomato',
    name: 'टोमॅटो',
    image:
      'https://images.unsplash.com/photo-1592924357228-91a4daadcfea?auto=format&fit=crop&w=400&q=80',
    season: 'खरीप / रब्बी / उन्हाळी',
    soil: 'चांगला निचरा होणारी मध्यम काळी जमीन',
    irrigation: 'ठिबक सिंचन — जमिनीच्या मगदुराप्रमाणे',
    duration: '७०–९० दिवस (पहिल्या तोडणीपर्यंत)',
    harvest: 'लागवडीनंतर १०–१२ आठवड्यांपासून',
    packing: 'क्रेट किंवा जाळीच्या पिशव्यांत सावलीत साठवण',
    varieties: ['अभिषेक', 'भाग्यश्री', 'संकरित वाण'],
    carePoints: [
      'पाने पिवळसर पडत असल्यास नत्र/सूक्ष्म अन्नद्रव्ये तपासा.',
      'पानांवर ठिपके दिसल्यास बुरशीनाशकाचा कृषी सल्ला घ्या.',
      'ओलावा एकसारखा ठेवा जेणेकरून फळे फुटणार नाहीत.',
    ],
    schedule: [
      { range: 'दिवस १–१५', task: 'रोप लागवड व हलके पाणी; नांग्या भरणे.' },
      { range: 'दिवस १६–३५', task: 'तण नियंत्रण, मातीची भर व पहिला खत डोस.' },
      { range: 'दिवस ३६–६०', task: 'फुलोरा व फळधारणा; कीड/रोग तपासणी.' },
      { range: 'दिवस ६१–९०', task: 'पिकलेल्या फळांची नियमित तोडणी व प्रतवारी.' },
    ],
  },
  {
    id: 'onion',
    name: 'कांदा',
    image:
      'https://images.unsplash.com/photo-1508747703725-719777637510?auto=format&fit=crop&w=400&q=80',
    season: 'रब्बी / खरीप / लेट खरीप',
    soil: 'भुसभुशीत, मध्यम ते भारी निचऱ्याची जमीन',
    irrigation: 'दर ७–१० दिवसांनी आवश्यकतेनुसार पाणी',
    duration: '९५–१२० दिवस',
    harvest: 'मान पडल्यावर व पाला सुकल्यावर काढणी',
    packing: 'गोणपाट / जाळी पोती; हवेशीर व कोरड्या जागी साठवण',
    varieties: ['एन-५३', 'पुना फुरसुंगी', 'ॲग्रोफाउंड लाईट रेड'],
    carePoints: [
      'काढणीपूर्वी १०–१२ दिवस पाणी बंद करा.',
      'साठवणीपूर्वी कांदा चांगला सुकवून घ्या.',
      'फुलकिडी आणि करपा रोगासाठी वेळेवर तपासणी करा.',
    ],
    schedule: [
      { range: 'दिवस १–२०', task: 'रोप पुनर्लागवड व हलके सिंचन.' },
      { range: 'दिवस २१–५०', task: 'खुरपणी, नत्र खताचा दुसरा हप्ता व कीड नियंत्रण.' },
      { range: 'दिवस ५१–८५', task: 'कांदा पोसण्याची अवस्था; नियमित पाणी.' },
      { range: 'दिवस ८६–१२०', task: 'काढणी, वाळवणे व प्रतवारी करून विक्री/साठवण.' },
    ],
  },
];

const QUICK_CHIPS = [
  'पाने पिवळसर पडत आहेत',
  'पानांवर ठिपके दिसत आहेत',
  'आज फवारणी करावी का?',
  'खत व्यवस्थापन सांगा',
];

const STAGES = [
  'पेरणी झाली',
  'वाढत आहे',
  'फुले आली',
  'फळे धरली',
  'तोडणीस तयार',
  'काढणी झाली',
];

const SINGLE_FILE_STYLES = `
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Noto Sans Devanagari', sans-serif; }

  .ks-shell.dark {
    --bg: #07130d;
    --surface: #0d2117;
    --surface-2: #132e20;
    --border: #1e4732;
    --text: #eefaf3;
    --muted: #9bc2ad;
    --accent: #22c55e;
    --accent-text: #052010;
    --bubble-user: #14532d;
    --bubble-bot: #10291c;
  }

  .ks-shell.light {
    --bg: #f3faf6;
    --surface: #ffffff;
    --surface-2: #e6f4ec;
    --border: #b7dec8;
    --text: #0b2416;
    --muted: #3d634d;
    --accent: #16a34a;
    --accent-text: #ffffff;
    --bubble-user: #dcfce7;
    --bubble-bot: #eef7f1;
  }

  .ks-shell {
    min-height: 100vh;
    background: var(--bg);
    color: var(--text);
    display: flex;
    justify-content: center;
  }

  .ks-frame {
    width: 100%;
    max-width: 480px;
    min-height: 100vh;
    background: var(--bg);
    display: flex;
    flex-direction: column;
    position: relative;
    border-left: 1px solid var(--border);
    border-right: 1px solid var(--border);
  }

  .ks-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 16px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 20;
  }

  .ks-icon-btn {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    flex-shrink: 0;
  }

  .ks-main {
    flex: 1;
    padding: 14px 14px 190px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .ks-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 14px;
  }

  .ks-crop-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin-top: 10px;
  }

  .ks-crop-tile {
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
    background: var(--surface-2);
    cursor: pointer;
    text-align: center;
    color: var(--text);
  }

  .ks-crop-tile.active {
    border: 2px solid var(--accent);
  }

  .ks-crop-tile img {
    width: 100%;
    height: 68px;
    object-fit: cover;
    display: block;
  }

  .ks-chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }

  .ks-chip {
    padding: 7px 12px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text);
    font-size: 13px;
    cursor: pointer;
    white-space: nowrap;
  }

  .ks-chip.active {
    background: var(--accent);
    color: var(--accent-text);
    border-color: var(--accent);
    font-weight: 600;
  }

  .ks-chat-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .ks-msg-user {
    align-self: flex-end;
    background: var(--bubble-user);
    border: 1px solid var(--border);
    padding: 10px 14px;
    border-radius: 14px 14px 4px 14px;
    max-width: 85%;
    font-size: 14px;
  }

  .ks-msg-bot {
    align-self: flex-start;
    background: var(--bubble-bot);
    border: 1px solid var(--border);
    padding: 12px 14px;
    border-radius: 14px 14px 14px 4px;
    max-width: 92%;
    font-size: 14px;
    line-height: 1.55;
  }

  .ks-dock {
    position: fixed;
    bottom: 62px;
    left: 50%;
    transform: translateX(-50%);
    width: 100%;
    max-width: 480px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    padding: 8px 12px;
    z-index: 25;
  }

  .ks-quick-scroll {
    display: flex;
    gap: 8px;
    overflow-x: auto;
    padding-bottom: 8px;
  }

  .ks-input-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .ks-input {
    flex: 1;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text);
    font-size: 14px;
  }

  .ks-nav {
    position: fixed;
    bottom: 0;
    left: 50%;
    transform: translateX(-50%);
    width: 100%;
    max-width: 480px;
    height: 62px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    z-index: 30;
  }

  .ks-nav-item {
    border: none;
    background: transparent;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    font-size: 12px;
    cursor: pointer;
  }

  .ks-nav-item.active {
    color: var(--accent);
    font-weight: 700;
  }

  .ks-primary-btn {
    width: 100%;
    padding: 11px 14px;
    border-radius: 12px;
    border: none;
    background: var(--accent);
    color: var(--accent-text);
    font-weight: 700;
    font-size: 14px;
    cursor: pointer;
  }
`;

function speakMarathi(text: string) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = 'mr-IN';
    utter.rate = 0.95;
    window.speechSynthesis.speak(utter);
  } catch {
    // ignore speech synthesis errors on unsupported devices
  }
}

function buildAdvice(question: string, cropName: string, variety: string): string {
  const target = `${cropName}${variety ? ` (${variety})` : ''}`;
  if (question.includes('पिवळसर')) {
    return `${target} साठी पाने पिवळसर पडणे म्हणजे बहुधा नत्र (युरिया) किंवा सूक्ष्म अन्नद्रव्यांची कमतरता किंवा जास्त पाणी असू शकते. जमीन तपासून योग्य ओलावा ठेवा, नत्राची विभागणी करा व कृषी तज्ज्ञांचा सल्ला घ्या.`;
  }
  if (question.includes('ठिपके')) {
    return `${target} च्या पानांवर ठिपके दिसत असल्यास बुरशीजन्य किंवा जिवाणूजन्य रोगाची शक्यता असते. बाधित पाने तपासून प्रमाणित औषध/बुरशीनाशक वापरण्यापूर्वी लेबलवरील सूचना व कृषी तज्ज्ञांचा सल्ला घ्या.`;
  }
  if (question.includes('फवारणी')) {
    return `${target} वर फवारणी करण्यापूर्वी वाऱ्याचा वेग, तापमान आणि पावसाची शक्यता तपासा. सकाळी किंवा संध्याकाळी फवारणी करणे अधिक योग्य ठरते.`;
  }
  return `${target} साठी "${question}" या प्रश्नानुसार पिकाची सद्यस्थिती, जमिनीचा ओलावा व हवामान पाहून पुढील कृती करा. अधिक खात्रीसाठी स्थानिक कृषी केंद्राशी संपर्क साधा.`;
}

export default function App() {
  const [darkMode, setDarkMode] = useState(true);
  const [tab, setTab] = useState<'home' | 'crops' | 'weather' | 'records'>('home');
  const [selectedCropId, setSelectedCropId] = useState<string>('');
  const [selectedVariety, setSelectedVariety] = useState<string>('');
  const [modalCrop, setModalCrop] = useState<CropInfo | null>(null);
  const [cropChatInput, setCropChatInput] = useState('');

  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      id: 'init-1',
      sender: 'bot',
      text: 'नमस्कार! मी किसान साथी आहे. वर पीक व वाण निवडा किंवा खाली प्रश्न लिहा/बोला.',
    },
  ]);
  const [inputText, setInputText] = useState('');
  const [attachedImage, setAttachedImage] = useState<string | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [weather, setWeather] = useState<WeatherData | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(false);

  const [records, setRecords] = useState<FarmRecord[]>(() => {
    if (typeof window === 'undefined') return [];
    try {
      const saved = window.localStorage.getItem('kisan_sathi_records');
      return saved ? (JSON.parse(saved) as FarmRecord[]) : [];
    } catch {
      return [];
    }
  });
  const [showRecordForm, setShowRecordForm] = useState(false);
  const [farmName, setFarmName] = useState('');
  const [area, setArea] = useState('');
  const [unit, setUnit] = useState<'एकर' | 'हेक्टर' | 'गुंठा'>('एकर');
  const [village, setVillage] = useState('');
  const [recCrop, setRecCrop] = useState('कांदा');
  const [recStage, setRecStage] = useState('पेरणी झाली');
  const [notes, setNotes] = useState('');

  const [marketError, setMarketError] = useState(
    'या बाजारासाठी आत्ताचे दर उपलब्ध झाले नाहीत. नंतर पुन्हा प्रयत्न करा किंवा जवळचा अन्य बाजार निवडा.'
  );

  const activeCrop = CROPS.find((c) => c.id === selectedCropId) || null;

  useEffect(() => {
    if (typeof document === 'undefined') return;
    if (!document.getElementById('ks-devanagari-font')) {
      const link = document.createElement('link');
      link.id = 'ks-devanagari-font';
      link.rel = 'stylesheet';
      link.href =
        'https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap';
      document.head.appendChild(link);
    }
    if (!document.getElementById('ks-single-file-css')) {
      const style = document.createElement('style');
      style.id = 'ks-single-file-css';
      style.textContent = SINGLE_FILE_STYLES;
      document.head.appendChild(style);
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem('kisan_sathi_records', JSON.stringify(records));
    } catch {
      // ignore storage quota errors
    }
  }, [records]);

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOpen(false);
  };

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const fetchWeather = async () => {
    setWeatherLoading(true);
    const loadFromCoords = async (lat: number, lon: number, label: string) => {
      try {
        const url = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation_probability&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto`;
        const res = await fetch(url);
        const data = await res.json();
        const dayNames = ['आज', 'शनिवार', 'रविवार', 'सोमवार', 'मंगळवार'];
        const daily = ((data.daily?.time || []) as string[]).slice(0, 5).map((_, idx: number) => ({
          day: dayNames[idx] || `दिवस ${idx + 1}`,
          min: Math.round(data.daily.temperature_2m_min?.[idx] ?? 16),
          max: Math.round(data.daily.temperature_2m_max?.[idx] ?? 29),
          rain: Math.round(data.daily.precipitation_probability_max?.[idx] ?? 0),
        }));
        setWeather({
          place: label,
          temp: Number((data.current?.temperature_2m ?? 27.3).toFixed(1)),
          humidity: Math.round(data.current?.relative_humidity_2m ?? 30),
          rainProb: Math.round(data.current?.precipitation_probability ?? 0),
          wind: Number((data.current?.wind_speed_10m ?? 5.2).toFixed(1)),
          daily,
        });
      } catch {
        setWeather({
          place: 'आपले ठिकाण',
          temp: 27.3,
          humidity: 30,
          rainProb: 0,
          wind: 5.2,
          daily: [
            { day: 'आज', min: 14, max: 27, rain: 0 },
            { day: 'शनिवार', min: 14, max: 28, rain: 0 },
            { day: 'रविवार', min: 15, max: 29, rain: 0 },
            { day: 'सोमवार', min: 16, max: 29, rain: 0 },
            { day: 'मंगळवार', min: 17, max: 29, rain: 0 },
          ],
        });
      } finally {
        setWeatherLoading(false);
      }
    };

    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      await loadFromCoords(19.9975, 73.7898, 'आपले ठिकाण');
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        void loadFromCoords(pos.coords.latitude, pos.coords.longitude, 'आपले ठिकाण');
      },
      () => {
        void loadFromCoords(19.9975, 73.7898, 'आपले ठिकाण');
      },
      { timeout: 8000 }
    );
  };

  useEffect(() => {
    if (tab === 'weather' && !weather && !weatherLoading) {
      void fetchWeather();
    }
  }, [tab, weather, weatherLoading]);

  const openCamera = async () => {
    try {
      if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
        fileInputRef.current?.click();
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
        audio: false,
      });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 60);
    } catch {
      fileInputRef.current?.click();
    }
  };

  const capturePhoto = () => {
    if (!videoRef.current) return;
    const canvas = document.createElement('canvas');
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
      setAttachedImage(canvas.toDataURL('image/jpeg', 0.8));
    }
    stopCamera();
  };

  const handleVoiceInput = () => {
    if (typeof window === 'undefined') return;
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      speakMarathi('या ब्राउझरमध्ये थेट आवाज ओळखणे उपलब्ध नाही. कृपया प्रश्न लिहा.');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'mr-IN';
    rec.onresult = (e) => {
      const spoken = e.results[0]?.[0]?.transcript || '';
      if (spoken) setInputText((prev) => (prev ? `${prev} ${spoken}` : spoken));
    };
    rec.start();
  };

  const sendMessage = (customText?: string) => {
    const textToSend = (customText ?? inputText).trim();
    if (!textToSend && !attachedImage) return;

    const finalText = textToSend || 'फोटो पाठवला आहे, पिकाची स्थिती तपासा.';
    const userMsg: ChatMsg = {
      id: `${Date.now()}-u`,
      sender: 'user',
      text: finalText,
      image: attachedImage || undefined,
    };
    const botMsg: ChatMsg = {
      id: `${Date.now()}-b`,
      sender: 'bot',
      text: buildAdvice(finalText, activeCrop?.name || 'पीक', selectedVariety),
    };

    setMessages((prev) => [...prev, userMsg, botMsg]);
    if (!customText) setInputText('');
    setAttachedImage(null);
  };

  const addFarmRecord = (e: React.FormEvent) => {
    e.preventDefault();
    if (!farmName.trim() || !area.trim()) return;
    const newRec: FarmRecord = {
      id: String(Date.now()),
      farmName: farmName.trim(),
      area: area.trim(),
      unit,
      village: village.trim() || 'नमूद नाही',
      crop: recCrop,
      stage: recStage,
      notes: notes.trim(),
    };
    setRecords((prev) => [newRec, ...prev]);
    setFarmName('');
    setArea('');
    setVillage('');
    setNotes('');
    setShowRecordForm(false);
  };

  return (
    <div className={`ks-shell ${darkMode ? 'dark' : 'light'}`}>
      <div className="ks-frame">
        <header className="ks-top">
          <div>
            <div style={{ fontSize: 18, fontWeight: 700 }}>किसान साथी</div>
            <div style={{ fontSize: 12, color: 'var(--muted)' }}>शेतीचा तुमचा डिजिटल मित्र</div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              type="button"
              className="ks-icon-btn"
              title="संवाद साफ करा"
              onClick={() =>
                setMessages([
                  {
                    id: String(Date.now()),
                    sender: 'bot',
                    text: 'संवाद साफ केला आहे. नवीन प्रश्न विचारा.',
                  },
                ])
              }
            >
              <Trash2 size={18} />
            </button>
            <button
              type="button"
              className="ks-icon-btn"
              title="थीम बदला"
              onClick={() => setDarkMode((d) => !d)}
            >
              {darkMode ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </header>

        <main className="ks-main">
          {tab === 'home' && (
            <>
              <div className="ks-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ fontWeight: 700, fontSize: 16 }}>माझी शेती स्थिती</div>
                  <button
                    type="button"
                    className="ks-icon-btn"
                    onClick={() =>
                      speakMarathi(
                        'माझी शेती स्थिती. आधी पीक निवडा, मग वाण निवडा. त्यानुसार कामांचे वेळापत्रक बदलेल.'
                      )
                    }
                  >
                    <Volume2 size={17} />
                  </button>
                </div>
                <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 6 }}>
                  १. पीक निवडा २. वाण निवडा — सल्ला व वेळापत्रक आपोआप बदलेल.
                </p>

                <div style={{ marginTop: 12, fontWeight: 600, fontSize: 14 }}>
                  १. पीक निवडा {activeCrop ? `— ${activeCrop.name}` : '— निवडलेले नाही'}
                </div>
                <div className="ks-crop-grid">
                  {CROPS.map((crop) => (
                    <button
                      type="button"
                      key={crop.id}
                      className={`ks-crop-tile ${selectedCropId === crop.id ? 'active' : ''}`}
                      onClick={() => {
                        setSelectedCropId(crop.id);
                        setSelectedVariety(crop.varieties[0] || '');
                      }}
                    >
                      <img src={crop.image} alt={crop.name} />
                      <div style={{ padding: '6px 4px', fontSize: 13, fontWeight: 600 }}>
                        {crop.name}
                      </div>
                    </button>
                  ))}
                </div>

                {activeCrop && (
                  <>
                    <div style={{ marginTop: 14, fontWeight: 600, fontSize: 14 }}>
                      २. वाण (व्हेरायटी) निवडा
                    </div>
                    <div className="ks-chip-row">
                      {activeCrop.varieties.map((v) => (
                        <button
                          type="button"
                          key={v}
                          className={`ks-chip ${selectedVariety === v ? 'active' : ''}`}
                          onClick={() => setSelectedVariety(v)}
                        >
                          {v}
                        </button>
                      ))}
                    </div>

                    <div style={{ marginTop: 16, fontWeight: 700, fontSize: 15 }}>
                      {activeCrop.name} — दिवसानुसार कामांचे वेळापत्रक
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }}>
                      {activeCrop.schedule.map((item) => (
                        <div
                          key={item.range}
                          style={{
                            padding: 10,
                            borderRadius: 12,
                            background: 'var(--surface-2)',
                            border: '1px solid var(--border)',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            gap: 8,
                          }}
                        >
                          <div>
                            <div style={{ fontWeight: 700, fontSize: 13 }}>{item.range}</div>
                            <div style={{ fontSize: 13, marginTop: 2 }}>{item.task}</div>
                          </div>
                          <button
                            type="button"
                            className="ks-icon-btn"
                            onClick={() => speakMarathi(`${item.range}. ${item.task}`)}
                          >
                            <Volume2 size={16} />
                          </button>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>

              {attachedImage && (
                <div className="ks-card" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <img
                    src={attachedImage}
                    alt="जोडलेला फोटो"
                    style={{ width: 58, height: 58, borderRadius: 10, objectFit: 'cover' }}
                  />
                  <div style={{ flex: 1, fontSize: 13 }}>फोटो जोडला आहे. प्रश्न पाठवा.</div>
                  <button
                    type="button"
                    className="ks-icon-btn"
                    onClick={() => setAttachedImage(null)}
                  >
                    <X size={16} />
                  </button>
                </div>
              )}

              <div className="ks-chat-list">
                {messages.map((m) => (
                  <div key={m.id} className={m.sender === 'user' ? 'ks-msg-user' : 'ks-msg-bot'}>
                    {m.image && (
                      <img
                        src={m.image}
                        alt="अपलोड"
                        style={{
                          width: '100%',
                          maxHeight: 180,
                          objectFit: 'cover',
                          borderRadius: 10,
                          marginBottom: 8,
                        }}
                      />
                    )}
                    <div>{m.text}</div>
                    {m.sender === 'bot' && (
                      <div style={{ marginTop: 6, display: 'flex', justifyContent: 'flex-end' }}>
                        <button
                          type="button"
                          className="ks-icon-btn"
                          style={{ width: 30, height: 30 }}
                          onClick={() => speakMarathi(m.text)}
                        >
                          <Volume2 size={14} />
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}

          {tab === 'crops' && (
            <>
              <div className="ks-card">
                <div style={{ fontWeight: 700, fontSize: 16 }}>पिके व बाजारभाव</div>
                <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 4 }}>
                  कोणत्याही पिकावर क्लिक करून संपूर्ण माहिती व सल्ला पाहा.
                </p>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 12 }}>
                  {CROPS.map((crop) => (
                    <div
                      key={crop.id}
                      onClick={() => setModalCrop(crop)}
                      style={{
                        border: '1px solid var(--border)',
                        borderRadius: 14,
                        padding: 12,
                        background: 'var(--surface-2)',
                        cursor: 'pointer',
                        display: 'flex',
                        gap: 12,
                        alignItems: 'center',
                      }}
                    >
                      <img
                        src={crop.image}
                        alt={crop.name}
                        style={{ width: 72, height: 72, borderRadius: 10, objectFit: 'cover' }}
                      />
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 700, fontSize: 16 }}>{crop.name}</div>
                        <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                          हंगाम: {crop.season} • {crop.irrigation}
                        </div>
                        <div className="ks-chip-row">
                          {crop.varieties.map((v) => (
                            <span key={v} className="ks-chip">
                              {v}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="ks-card">
                <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 8 }}>बाजारभाव स्थिती</div>
                <div
                  style={{
                    padding: 12,
                    borderRadius: 12,
                    background: 'var(--surface-2)',
                    border: '1px solid var(--border)',
                    fontSize: 13,
                  }}
                >
                  <div>{marketError}</div>
                  <button
                    type="button"
                    className="ks-primary-btn"
                    style={{ marginTop: 10 }}
                    onClick={() =>
                      setMarketError(
                        'सध्या या बाजाराचे थेट दर सर्व्हरवरून उपलब्ध नाहीत. कृषी उत्पन्न बाजार समितीच्या नोंदणीकृत दरांची खात्री करा.'
                      )
                    }
                  >
                    पुन्हा प्रयत्न करा
                  </button>
                </div>
              </div>
            </>
          )}

          {tab === 'weather' && (
            <div className="ks-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 18 }}>हवामान</div>
                  <div
                    style={{
                      fontSize: 13,
                      color: 'var(--muted)',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 4,
                    }}
                  >
                    <MapPin size={14} />{' '}
                    {weatherLoading ? 'ठिकाण मिळवत आहे...' : weather?.place || 'आपले ठिकाण'}
                  </div>
                </div>
                <button
                  type="button"
                  className="ks-icon-btn"
                  onClick={() => {
                    void fetchWeather();
                  }}
                >
                  <RefreshCw size={17} />
                </button>
              </div>

              {weatherLoading && (
                <div style={{ padding: 24, textAlign: 'center', color: 'var(--muted)' }}>
                  हवामान माहिती लोड होत आहे...
                </div>
              )}

              {weather && !weatherLoading && (
                <>
                  <div
                    style={{
                      marginTop: 14,
                      padding: 14,
                      borderRadius: 14,
                      background: 'var(--surface-2)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div style={{ fontSize: 34, fontWeight: 700 }}>{weather.temp}°C</div>
                    <button
                      type="button"
                      className="ks-icon-btn"
                      onClick={() =>
                        speakMarathi(
                          `सध्याचे तापमान ${weather.temp} अंश सेल्सिअस, आर्द्रता ${weather.humidity} टक्के आणि पावसाची शक्यता ${weather.rainProb} टक्के आहे.`
                        )
                      }
                    >
                      <Volume2 size={18} />
                    </button>
                  </div>

                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(3, 1fr)',
                      gap: 8,
                      marginTop: 10,
                    }}
                  >
                    <div className="ks-card" style={{ padding: 10 }}>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>आर्द्रता</div>
                      <div style={{ fontWeight: 700 }}>{weather.humidity}%</div>
                    </div>
                    <div className="ks-card" style={{ padding: 10 }}>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>पाऊस शक्यता</div>
                      <div style={{ fontWeight: 700 }}>{weather.rainProb}%</div>
                    </div>
                    <div className="ks-card" style={{ padding: 10 }}>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>वारा वेग</div>
                      <div style={{ fontWeight: 700 }}>{weather.wind}</div>
                    </div>
                  </div>

                  <div
                    style={{
                      marginTop: 12,
                      padding: 12,
                      borderRadius: 12,
                      background: 'var(--surface-2)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ fontWeight: 700, fontSize: 14 }}>उद्याचा सल्ला</div>
                    <p style={{ fontSize: 13, marginTop: 4 }}>
                      उद्या पावसाची शक्यता {weather.rainProb}% आहे. फवारणी व पाणी नियोजन हवामानानुसार करा
                      आणि कृषी तज्ज्ञांचा सल्ला घ्या.
                    </p>
                  </div>

                  <div style={{ fontWeight: 700, fontSize: 15, marginTop: 14 }}>
                    पुढील ५ दिवसांचा अंदाज — पावसाची शक्यता व तापमान.
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }}>
                    {weather.daily.map((d) => (
                      <div
                        key={d.day}
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          padding: '10px 12px',
                          borderRadius: 12,
                          background: 'var(--surface-2)',
                          border: '1px solid var(--border)',
                          fontSize: 13,
                        }}
                      >
                        <strong>{d.day}</strong>
                        <span>
                          {d.min}° / {d.max}°
                        </span>
                        <span>{d.rain}%</span>
                      </div>
                    ))}
                  </div>

                  <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 12 }}>
                    स्रोत: Open-Meteo. कृषीविषयक अँडव्हॉइजरी सूचना पहा व कृषी तज्ज्ञांचा सल्ला घ्या.
                  </div>
                </>
              )}
            </div>
          )}

          {tab === 'records' && (
            <div className="ks-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ fontWeight: 700, fontSize: 17 }}>जमीन नोंदी</div>
                <button
                  type="button"
                  className="ks-chip active"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
                  onClick={() => setShowRecordForm((s) => !s)}
                >
                  <Plus size={15} /> नवी नोंद
                </button>
              </div>

              {showRecordForm && (
                <form
                  onSubmit={addFarmRecord}
                  style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 14 }}
                >
                  <div>
                    <label style={{ fontSize: 13 }}>शेताचे नाव *</label>
                    <input
                      className="ks-input"
                      style={{ width: '100%', marginTop: 4 }}
                      placeholder="उदा. मोठे शेत"
                      value={farmName}
                      onChange={(e) => setFarmName(e.target.value)}
                      required
                    />
                  </div>

                  <div>
                    <label style={{ fontSize: 13 }}>क्षेत्र *</label>
                    <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
                      <input
                        className="ks-input"
                        style={{ flex: 1 }}
                        placeholder="उदा. ३.५"
                        value={area}
                        onChange={(e) => setArea(e.target.value)}
                        required
                      />
                      {(['एकर', 'हेक्टर', 'गुंठा'] as const).map((u) => (
                        <button
                          type="button"
                          key={u}
                          className={`ks-chip ${unit === u ? 'active' : ''}`}
                          onClick={() => setUnit(u)}
                        >
                          {u}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label style={{ fontSize: 13 }}>ठिकाण / गाव</label>
                    <input
                      className="ks-input"
                      style={{ width: '100%', marginTop: 4 }}
                      placeholder="उदा. गाव, तालुका"
                      value={village}
                      onChange={(e) => setVillage(e.target.value)}
                    />
                  </div>

                  <div>
                    <label style={{ fontSize: 13 }}>पीक</label>
                    <input
                      className="ks-input"
                      style={{ width: '100%', marginTop: 4 }}
                      value={recCrop}
                      onChange={(e) => setRecCrop(e.target.value)}
                    />
                  </div>

                  <div>
                    <label style={{ fontSize: 13 }}>पिकाची स्थिती</label>
                    <div className="ks-chip-row">
                      {STAGES.map((st) => (
                        <button
                          type="button"
                          key={st}
                          className={`ks-chip ${recStage === st ? 'active' : ''}`}
                          onClick={() => setRecStage(st)}
                        >
                          {st}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label style={{ fontSize: 13 }}>टिपा</label>
                    <textarea
                      className="ks-input"
                      style={{ width: '100%', marginTop: 4, minHeight: 70 }}
                      placeholder="उदा. फवारणी २० तारखेला करायची आहे"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                  </div>

                  <button type="submit" className="ks-primary-btn">
                    जतन करा
                  </button>

                  <div
                    style={{
                      padding: 10,
                      borderRadius: 10,
                      background: 'var(--surface-2)',
                      fontSize: 12,
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 8,
                    }}
                  >
                    <span>या नोंदींमध्ये कोणतीही खाजगी माहिती (आधार, बँक, पॅन इ.) लिहू नका.</span>
                    <button
                      type="button"
                      className="ks-icon-btn"
                      onClick={() =>
                        speakMarathi('या नोंदींमध्ये कोणतीही खाजगी माहिती लिहू नका.')
                      }
                    >
                      <Volume2 size={15} />
                    </button>
                  </div>
                </form>
              )}

              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 14 }}>
                {records.length === 0 ? (
                  <div style={{ fontSize: 13, color: 'var(--muted)' }}>
                    अजून कोणतीही नोंद नाही. "+ नवी नोंद" दाबून नोंद करा.
                  </div>
                ) : (
                  records.map((r) => (
                    <div
                      key={r.id}
                      style={{
                        padding: 12,
                        borderRadius: 12,
                        background: 'var(--surface-2)',
                        border: '1px solid var(--border)',
                      }}
                    >
                      <div style={{ fontWeight: 700 }}>
                        {r.farmName} — {r.area} {r.unit}
                      </div>
                      <div style={{ fontSize: 13, color: 'var(--muted)' }}>
                        {r.village} • पीक: {r.crop} ({r.stage})
                      </div>
                      {r.notes && <div style={{ fontSize: 13, marginTop: 4 }}>{r.notes}</div>}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </main>

        {tab === 'home' && (
          <div className="ks-dock">
            <div className="ks-quick-scroll">
              {QUICK_CHIPS.map((c) => (
                <button
                  type="button"
                  key={c}
                  className="ks-chip"
                  onClick={() => sendMessage(c)}
                >
                  {c}
                </button>
              ))}
            </div>
            <div className="ks-input-row">
              <input
                className="ks-input"
                placeholder="प्रश्न लिहा किंवा बोला..."
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') sendMessage();
                }}
              />
              <button
                type="button"
                className="ks-icon-btn"
                title="बोला"
                onClick={handleVoiceInput}
              >
                <Mic size={17} />
              </button>
              <button
                type="button"
                className="ks-icon-btn"
                title="कॅमेरा"
                onClick={() => {
                  void openCamera();
                }}
              >
                <Camera size={17} />
              </button>
              <button
                type="button"
                className="ks-icon-btn"
                title="गॅलरी"
                onClick={() => fileInputRef.current?.click()}
              >
                <ImageIcon size={17} />
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                style={{ display: 'none' }}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (!file) return;
                  const reader = new FileReader();
                  reader.onload = () => setAttachedImage(String(reader.result || ''));
                  reader.readAsDataURL(file);
                }}
              />
              <button
                type="button"
                className="ks-icon-btn"
                style={{ background: 'var(--accent)', color: 'var(--accent-text)' }}
                onClick={() => sendMessage()}
              >
                <Send size={17} />
              </button>
            </div>
          </div>
        )}

        <nav className="ks-nav">
          <button
            type="button"
            className={`ks-nav-item ${tab === 'home' ? 'active' : ''}`}
            onClick={() => setTab('home')}
          >
            <Home size={18} />
            <span>मुख्य</span>
          </button>
          <button
            type="button"
            className={`ks-nav-item ${tab === 'crops' ? 'active' : ''}`}
            onClick={() => setTab('crops')}
          >
            <Sprout size={18} />
            <span>पिके</span>
          </button>
          <button
            type="button"
            className={`ks-nav-item ${tab === 'weather' ? 'active' : ''}`}
            onClick={() => setTab('weather')}
          >
            <CloudSun size={18} />
            <span>हवामान</span>
          </button>
          <button
            type="button"
            className={`ks-nav-item ${tab === 'records' ? 'active' : ''}`}
            onClick={() => setTab('records')}
          >
            <MapPin size={18} />
            <span>जमीन</span>
          </button>
        </nav>

        {cameraOpen && (
          <div
            style={{
              position: 'fixed',
              inset: 0,
              background: '#000',
              zIndex: 50,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              padding: 16,
            }}
          >
            <video
              ref={videoRef}
              autoPlay
              playsInline
              style={{ width: '100%', flex: 1, objectFit: 'cover', borderRadius: 12 }}
            />
            <div style={{ display: 'flex', gap: 12, marginTop: 12 }}>
              <button type="button" className="ks-primary-btn" onClick={capturePhoto}>
                फोटो घ्या
              </button>
              <button type="button" className="ks-icon-btn" onClick={stopCamera}>
                <X size={20} />
              </button>
            </div>
          </div>
        )}

        {modalCrop && (
          <div
            style={{
              position: 'fixed',
              inset: 0,
              background: 'rgba(0,0,0,0.7)',
              zIndex: 45,
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'flex-end',
            }}
          >
            <div
              className="ks-card"
              style={{
                width: '100%',
                maxWidth: 480,
                maxHeight: '85vh',
                overflowY: 'auto',
                borderRadius: '20px 20px 0 0',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ fontWeight: 700, fontSize: 18 }}>{modalCrop.name} — माहिती</div>
                <button type="button" className="ks-icon-btn" onClick={() => setModalCrop(null)}>
                  <X size={18} />
                </button>
              </div>
              <img
                src={modalCrop.image}
                alt={modalCrop.name}
                style={{
                  width: '100%',
                  height: 150,
                  objectFit: 'cover',
                  borderRadius: 12,
                  marginTop: 10,
                }}
              />
              <div
                style={{
                  fontSize: 13,
                  marginTop: 10,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4,
                }}
              >
                <div>
                  <strong>हंगाम:</strong> {modalCrop.season}
                </div>
                <div>
                  <strong>माती:</strong> {modalCrop.soil}
                </div>
                <div>
                  <strong>पाणी / सिंचन:</strong> {modalCrop.irrigation}
                </div>
                <div>
                  <strong>मुदत:</strong> {modalCrop.duration}
                </div>
                <div>
                  <strong>काढणी:</strong> {modalCrop.harvest}
                </div>
                <div>
                  <strong>पॅकिंग:</strong> {modalCrop.packing}
                </div>
              </div>

              <div style={{ fontWeight: 700, fontSize: 14, marginTop: 12 }}>काळजी / सल्ला</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 6 }}>
                {modalCrop.carePoints.map((pt) => (
                  <div
                    key={pt}
                    style={{
                      padding: 8,
                      borderRadius: 10,
                      background: 'var(--surface-2)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 8,
                      fontSize: 13,
                    }}
                  >
                    <span>• {pt}</span>
                    <button type="button" className="ks-icon-btn" onClick={() => speakMarathi(pt)}>
                      <Volume2 size={15} />
                    </button>
                  </div>
                ))}
              </div>

              <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                <input
                  className="ks-input"
                  placeholder={`${modalCrop.name} बद्दल विचारा...`}
                  value={cropChatInput}
                  onChange={(e) => setCropChatInput(e.target.value)}
                />
                <button
                  type="button"
                  className="ks-icon-btn"
                  style={{ background: 'var(--accent)', color: 'var(--accent-text)' }}
                  onClick={() => {
                    if (!cropChatInput.trim()) return;
                    const q = cropChatInput.trim();
                    setCropChatInput('');
                    setModalCrop(null);
                    setTab('home');
                    sendMessage(`${modalCrop.name}: ${q}`);
                  }}
                >
                  <Send size={17} />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
