export type City = { name: string; lat: number; lon: number };

export type Investor = { name: string; city: City; lead: boolean };

export type Word = { text: string; start: number; end: number };

export type SceneKind = "hook" | "map" | "deal" | "chart" | "take";

/**
 * A shot inside a scene (seconds from the scene start): a b-roll picture, the scene's card, or the bare globe.
 * `video` is the extension point for the next visual pass: a clip can play inside this box the same way an image does.
 */
export type Beat = { kind: "image" | "card" | "globe" | "diagram" | "quote"; from: number; to: number; image?: string; video?: string; label?: string; text?: string; s0?: number; s1?: number; w?: number; h?: number; credit?: string; diagram?: Diagram; icon?: string; drawn?: string };

/**
 * A drawing on the deal scene's paper that explains what the company does, one per narration sentence (chips, models,
 * agents, the product). Labels and values come from the sentence itself; a value only when the narrator says it.
 */
export type DiagramIcon =
  | "chip" | "model" | "agent" | "shield" | "document" | "database" | "tool" | "user" | "app" | "server" | "money"
  | "globe" | "lock" | "alert" | "check" | "chat" | "code" | "bolt" | "rocket" | "factory" | "heart" | "car" | "plane" | "cart";
export type DiagramItem = { icon: DiagramIcon; label: string; value?: string };
export type Diagram = {
  kind: "flow" | "stack" | "compare" | "checklist" | "meter";
  title?: string;
  items: DiagramItem[];
  /** flow: index of the step that gets stopped (drawn with a red bar), or -1. */
  blocked?: number;
};

/** A place or fact that lands on the globe for a couple of seconds. */
export type Landing = { text: string; place: string; city: City; at: number };

/** One on-map event. The writer emits one of these every 2 to 4 seconds. */
export type VisualBeat = {
  at: number;
  kind: "fill" | "callout" | "count" | "tag";
  text: string;
  place?: string;
  city?: City;
  value?: number;
  /** Set by cues.ts: true when the event sits on the word that says it, false when it kept the writer's guess. */
  onWord?: boolean;
};

/** Quiet music under the voice. volume is a linear gain, about 0.08 for -22 dB. */
export type MusicBed = { src: string; volume: number };

/** A sound effect under the narration (capmap/score.py cues, made with Earshot). at: seconds from the scene start. */
export type Cue = { at: number; src: string; volume?: number };

export type Scene = {
  kind: SceneKind;
  /** Shots chosen after narration (capmap/broll.py). Without them the scene's card runs for the whole scene. */
  shots?: Beat[];
  narration: string;
  /** Path under public/, e.g. "episodes/2026-12-04-baseten/0.mp3". Optional: silent preview without it. */
  audio?: string;
  /** Seconds. Filled from the audio length by the TTS step; estimated from word count otherwise. */
  durationSec?: number;
  /** Seconds of silence to skip at the start of the audio file. Filled by the TTS step. */
  audioOffsetSec?: number;
  /** Word timings in seconds, relative to the scene start. Filled by the TTS step. */
  words?: Word[];
  /** Sound effects for this scene, written at render time (capmap/score.py cues). */
  cues?: Cue[];
};

export type ChartPoint = { label: string; value: number; display: string; highlight?: boolean };

export type Episode = {
  id: string;
  date: string; // display date, e.g. "Dec 4, 2026"
  kicker: string; // e.g. "SERIES G · AI INFRASTRUCTURE"
  headline: string; // hook card text
  /** Big on-screen hook for the first seconds, 3-6 words (a question or contrast). Drawn above the captions. */
  hookText?: string;
  company: {
    name: string;
    what: string;
    city: City;
    /** Company website domain, e.g. "baseten.co". Used to fetch its logo for the map callout. */
    site?: string;
    /** Company logo, path under public/. Filled by the source step. */
    logo?: string;
  };
  deal: {
    amount: string; // "$3B"
    amountValue: number; // 3000 (in $M) for the count-up
    round: string; // "Series G"
    valuation?: string; // "$30B"
  };
  investors: Investor[];
  chart?: { title: string; points: ChartPoint[]; footnote?: string };
  take: string;
  /** Yes/no question for the comments, under 70 characters, shown with the take. Story-shape: the payoff line. */
  question?: string;
  /** control or story-shape. Drives pace and the A/B tag. */
  scriptVariant?: string;
  /** roundup episodes use the short scene join. Deal episodes leave this unset. */
  format?: string;
  /** famous-stake, origin, deal, carousel, yc, roundup. investor-map is reserved and not set here. */
  testFormat?: string;
  /** name: first frame is the famous name plus the amount chip. place: the map punch-in stays. */
  leadFrame?: "name" | "place";
  /** When true and company.logo is already on the episode, the hook may show that logo. */
  hookLogo?: boolean;
  /** Origin episodes: earlier stops, in order. The company city is the end of the route. */
  route?: { name: string; city: City }[];
  /** The opening cover (first ~1.1 s, also the grid thumbnail): one giant word on a brand-green field, an optional
   *  cut-out of the story's famous face overlapping it, and a tilted label strip with the fact. */
  punch?: { word: string; label?: string; cutout?: string; credit?: string };
  /** Series label for non-deal episodes, e.g. "EXPLAINING THIS YC STARTUP". Drawn above the hook line. */
  series?: string;
  /** The video's look (look.tsx): "classic" (satellite globe, beige page) by default, or "pastel" (flat vector). */
  look?: "classic" | "pastel";
  /** Optional bed. When set, it loops under the narration at `volume`. */
  music?: MusicBed;
  /** Optional landings. When omitted, the template spaces the company and investors every 4 seconds. */
  landings?: Landing[];
  /** Writer beat list. When omitted, the template builds one from the word timings. */
  visuals?: VisualBeat[];
  source: {
    name: string;
    url: string;
    /** The article's own headline and date, exactly as published. Drawn as the headline card. */
    title?: string;
    published?: string;
    /** The outlet's own logo/icon, path under public/. Drawn in the headline card's header. */
    logo?: string;
    /** The article's lead image (og:image), path under public/. Shown as the labeled media inset. */
    image?: string;
    /** Label over the media inset, e.g. "BASETEN CEO TUHIN SRIVASTAVA". Defaults to the company name. */
    imageLabel?: string;
  };
  scenes: Scene[];
};
