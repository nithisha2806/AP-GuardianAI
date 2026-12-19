import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';

export interface GuidedStep {
  id: string;
  chapter: string;
  route: string;
  minSec: number;
  subtitle: string;
  action?: () => Promise<void>;
}

interface PresenterContextValue {
  active: boolean;
  paused: boolean;
  recording: boolean;
  voiceEnabled: boolean;
  selectedVoiceName: string;
  availableVoices: string[];
  stepIdx: number;
  secondsLeft: number;
  stepElapsedSec: number;
  elapsedTotalSec: number;
  pulseTick: number;
  steps: GuidedStep[];
  lastResult: any;
  lastCompare: any;
  recordedVideoUrl: string | null;
  recordedFileName: string;
  ttsStatus: string;
  setVoiceEnabled: React.Dispatch<React.SetStateAction<boolean>>;
  setSelectedVoiceName: React.Dispatch<React.SetStateAction<string>>;
  startTour: (withRecording: boolean) => Promise<void>;
  stopTour: () => void;
  togglePause: () => void;
  goToStep: (idx: number) => void;
}

const DemoPresenterContext = createContext<PresenterContextValue | null>(null);

export const useDemoPresenter = () => {
  const ctx = useContext(DemoPresenterContext);
  if (!ctx) throw new Error('useDemoPresenter must be used inside DemoPresenterProvider');
  return ctx;
};

export const DemoPresenterProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const [active, setActive] = useState(false);
  const [paused, setPaused] = useState(false);
  const [recording, setRecording] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [availableVoices] = useState<string[]>(['Microsoft Zira (Female Studio WAV)']);
  const [selectedVoiceName, setSelectedVoiceName] = useState('Microsoft Zira (Female Studio WAV)');
  const [stepIdx, setStepIdx] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(25);
  const [stepElapsedSec, setStepElapsedSec] = useState(0);
  const [elapsedTotalSec, setElapsedTotalSec] = useState(0);
  const [pulseTick, setPulseTick] = useState(0);
  const [lastResult, setLastResult] = useState<any>(null);
  const [lastCompare, setLastCompare] = useState<any>(null);
  const [recordedVideoUrl, setRecordedVideoUrl] = useState<string | null>(null);
  const [recordedFileName, setRecordedFileName] = useState('ap-guardian-ai-demo.webm');
  const [ttsStatus, setTtsStatus] = useState('');

  const executedStepRef = useRef<number>(-1);
  const audioPlayingRef = useRef<boolean>(false);
  const audioStartedAtRef = useRef<number>(0);
  const secondsLeftRef = useRef<number>(25);
  const stepIdxRef = useRef<number>(0);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const ttsCacheRef = useRef<Map<string, ArrayBuffer>>(new Map());

  const audioCtxRef = useRef<AudioContext | null>(null);
  const audioDestRef = useRef<MediaStreamAudioDestinationNode | null>(null);
  const keepAliveStartedRef = useRef<boolean>(false);
  const currentSourceRef = useRef<AudioBufferSourceNode | null>(null);

  const ensureAudioGraph = () => {
    if (!audioCtxRef.current) {
      const Ctx = window.AudioContext || (window as any).webkitAudioContext;
      const ctx = new Ctx();
      const dest = ctx.createMediaStreamDestination();
      audioCtxRef.current = ctx;
      audioDestRef.current = dest;
    }
    const ctx = audioCtxRef.current;
    const dest = audioDestRef.current!;
    if (ctx.state === 'suspended') {
      ctx.resume().catch(() => {});
    }
    if (!keepAliveStartedRef.current) {
      const osc = ctx.createOscillator();
      const silentGain = ctx.createGain();
      silentGain.gain.value = 0.0;
      osc.connect(silentGain);
      silentGain.connect(dest);
      osc.start();
      keepAliveStartedRef.current = true;
    }
    return { ctx, dest };
  };

  const stopCurrentAudio = () => {
    if (currentSourceRef.current) {
      try {
        currentSourceRef.current.onended = null;
        currentSourceRef.current.stop();
      } catch {
        // ignore
      }
      currentSourceRef.current.disconnect();
      currentSourceRef.current = null;
    }
    audioPlayingRef.current = false;
  };

  // 16 deep, story-driven chapters (~6.5 minutes) thoroughly explaining the project + every single scenario
  const steps: GuidedStep[] = [
    {
      id: 'intro-problem',
      chapter: '1/16 • What Is AP Guardian AI & The Real-World Problem',
      route: '/',
      minSec: 26,
      subtitle:
        'Welcome to AP Guardian AI 2.0, an autonomous, stateful, and self-learning financial investigation platform. In the real world, enterprise Accounts Payable teams lose massive amounts of time and money manually checking invoices for damaged deliveries, fake bank-account scams, duplicate or split invoices, and repeated contract overcharges. Traditional rule-based automation only checks clean digital numbers, so it fails whenever evidence is handwritten, buried in contracts, or spread across past incidents.',
    },
    {
      id: 'how-different',
      chapter: '2/16 • Executive Command & How Our Architecture Differs',
      route: '/',
      minSec: 24,
      subtitle:
        'What makes AP Guardian AI 2.0 different is its coordinated multi-agent architecture. On the Executive Dashboard, every KPI uses deterministic Decimal math from PostgreSQL: tracking total invoice value, amount on hold, vendor spend versus disputed exposure, maturity forecasts, and early-payment savings. Under the hood, our agents combine Multimodal Vision, FastMCP ERP tools, LangGraph checkpoints, Neo4j GraphRAG, and Vectorize Hindsight memory.',
    },
    {
      id: 'doc-intelligence',
      chapter: '3/16 • Visual Document Intelligence & Coordinate Proof',
      route: '/documents',
      minSec: 22,
      subtitle:
        'In Document Intelligence, AP Guardian reads digital PDFs, scanned invoices, handwritten Goods Receipt Notes, and multi-clause contracts. Using Docling, PyMuPDF, RapidOCR, and a swappable Gemini or Qwen Vision adapter, every extracted field retains its exact page number, confidence score, and real bounding-box coordinates—never faking coordinates—and logs every human correction.',
    },
    {
      id: 'scen-a-run',
      chapter: '4/16 • Scenario A Problem: Handwritten Delivery Discrepancy',
      route: '/demo',
      minSec: 24,
      subtitle:
        'Let us walk through Signature Scenario A: Handwritten Proof-of-Delivery Intelligence. Apex Electronics submits invoice INV-2026-1001 for 100 laptops at forty-five thousand rupees each, totaling forty-five lakh rupees. Because the invoice matches Purchase Order PO-2026-1001, an ordinary AP system would blindly approve full payment. Instead, we click Investigate Everything in Financial Forensics Mode.',
      action: async () => {
        const res = await api.launchScenario('scenario_a', 'FORENSICS');
        setLastResult(res);
      },
    },
    {
      id: 'scen-a-resolve',
      chapter: '5/16 • Scenario A Resolution: Scanned GRN Highlight & Partial Pay',
      route: '/investigate/INV-2026-1001',
      minSec: 30,
      subtitle:
        'Inside the Split-Screen Workspace, AP Guardian switches to the scanned warehouse Goods Receipt Note and highlights the handwritten remark "12 boxes damaged, 88 accepted" directly on the image. Then on the right panel, it shows the Multi-Agent Timeline and live FastMCP tool calls: retrieving contract Clause 6.4, calculating five lakh forty thousand rupees disputed value for the 12 damaged laptops, recommending partial payment of thirty-nine lakh sixty thousand rupees for 88 accepted units, and pausing at a LangGraph checkpoint.',
    },
    {
      id: 'mcp-inspector',
      chapter: '6/16 • Official Python MCP ERP Server & Security',
      route: '/mcp',
      minSec: 19,
      subtitle:
        'Here in MCP Tool Activity, judges can inspect every real JSON-RPC call made to our Official Python MCP Server. Rather than giving an AI raw SQL access, our FastMCP server exposes 11 read tools and 6 authorization-gated write tools with parameterized queries, tenant isolation, role checks, and append-only audit logging.',
    },
    {
      id: 'scen-b-bec',
      chapter: '7/16 • Scenario B Problem: Business Email Compromise',
      route: '/fraud',
      minSec: 28,
      subtitle:
        'Now let us examine Signature Scenario B: Business Email Compromise and Bank Hijack. Nexus Cloud Components has an approved vendor domain of vendor-billing.com and a registered HDFC bank account ending in 4821. An attacker sends invoice INV-2026-2002 and an urgent email from lookalike domain vendor-billing.co requesting eighteen-and-a-half lakh rupees be diverted to a new ICICI account ending in 9904. AP Guardian detects the domain spoof, generates this forensic report, freezes payment immediately, and blocks the fake phone number inside the attacker email.',
      action: async () => {
        const res = await api.launchScenario('scenario_b', 'FORENSICS');
        setLastResult(res);
      },
    },
    {
      id: 'scen-b-voice',
      chapter: '8/16 • Scenario B Resolution: CFO-Only Twilio Voice Check',
      route: '/voice',
      minSec: 24,
      subtitle:
        'To resolve Scenario B safely, AP Guardian never updates vendor bank details automatically and never calls phone numbers supplied inside suspicious emails. In the Voice Verification Centre, only a CFO or AP Manager can trigger a Twilio Programmable Voice call—strictly to the vendor’s previously registered VP of Finance, Rajesh Menon—using a controlled script that never exposes existing confidential bank details.',
    },
    {
      id: 'scen-c-problem',
      chapter: '9/16 • Scenario C Problem: Contract Overcharge & Memory Test',
      route: '/demo',
      minSec: 26,
      subtitle:
        'Signature Scenario C demonstrates Autonomous Vendor Dispute Resolution and Hindsight Learning. Our signed contract CNT-ABC-2026 locks Cloud Edge Gateway modules at one thousand rupees per unit. However, ABC Technologies invoices 250 units at one thousand two hundred rupees each, creating an exact fifty thousand rupee overcharge. We run Memory versus No-Memory on the exact same invoice right now.',
      action: async () => {
        const cmp = await api.compareMemory('INV-2026-3003');
        setLastCompare(cmp);
      },
    },
    {
      id: 'scen-c-split',
      chapter: '10/16 • Scenario C Resolution: Contract Clause & Email Loop',
      route: '/investigate/INV-2026-3003',
      minSec: 24,
      subtitle:
        'In the Split-Screen Workspace for Scenario C, AP Guardian highlights Clause 4.2 directly on the contract PDF, recalls ABC Technologies’ prior pricing dispute INV-2025-8812 from Hindsight, drafts a professional vendor clarification email held for human approval, ingests vendor replies safely through a webhook without auto-modifying the ledger, and pauses for fifty thousand rupee manager approval.',
    },
    {
      id: 'hindsight-banks',
      chapter: '11/16 • Hindsight Isolated Memory & Conflict Detection',
      route: '/memory',
      minSec: 24,
      subtitle:
        'Inside the Hindsight Memory Explorer, every organization and vendor has strict memory bank isolation. We run a live Reflect query on ABC Technologies’ bank right now. Hindsight executes genuine retain, recall, and reflect operations plus Memory Conflict Detection—ensuring that if an older remembered policy conflicts with our stricter FY2026 policy, current verified evidence always wins.',
    },
    {
      id: 'hitl-approvals',
      chapter: '12/16 • Human Approval Centre: Live Checkpoint Resume',
      route: '/approvals',
      minSec: 24,
      subtitle:
        'Here in the Human Approval Centre, every paused LangGraph workflow waits safely in its persistent checkpoint across page refreshes and server restarts. Watch as an AP Manager approves Scenario A right now—resuming LangGraph from its paused checkpoint, updating ERP status safely, and retaining the verified resolution back into Hindsight.',
    },
    {
      id: 'graph-splitting',
      chapter: '13/16 • Bonus Scenario: Invoice Splitting & Neo4j GraphRAG',
      route: '/graph',
      minSec: 26,
      subtitle:
        'In our Bonus Scenario, Vertex Logistics submits three separate invoices just under our one-lakh auto-approval limit within 48 hours, totaling two lakh eighty-one thousand five hundred rupees. Launching this scenario and running GraphRAG on our Neo4j Financial Relationship Graph exposes both the invoice-splitting pattern and a shared bank account and physical address with Orion Freight for investigation.',
      action: async () => {
        await api.launchScenario('splitting', 'FORENSICS');
      },
    },
    {
      id: 'vendors-payments',
      chapter: '14/16 • Vendor Risk Matrix & Payment Journey',
      route: '/vendors',
      minSec: 19,
      subtitle:
        'In Vendor Intelligence and Payment Journey, finance teams monitor vendor YTD spend versus disputed exposure, unauthorized bank-change history, and scheduled versus on-hold payments—with strict financial safeguards guaranteeing AP Guardian never transfers funds autonomously.',
    },
    {
      id: 'analytics-benford',
      chapter: '15/16 • Benford’s Law Forensics & Evaluation',
      route: '/analytics',
      minSec: 19,
      subtitle:
        'In Analytics and Evaluation, AP Guardian plots Benford’s Law first-digit anomaly checks across all invoices, risk score histograms, and real measured extraction accuracy, precision, and recall computed directly from labeled records.',
    },
    {
      id: 'policies-closing',
      chapter: '16/16 • Policy Drift, Forensic Dossiers & Impact',
      route: '/policies',
      minSec: 23,
      subtitle:
        'Finally, Policy Management tracks versioned approval policies and detects policy drift across open invoices, while Forensic Dossiers export complete audit trails. AP Guardian AI 2.0 sees every document, connects every transaction, remembers every incident, and protects every payment: one financial incident teaches the agent, and the next incident proves that it learned. Thank you.',
    },
  ];

  const fetchTtsBuffer = async (text: string): Promise<ArrayBuffer | null> => {
    const cached = ttsCacheRef.current.get(text);
    if (cached) return cached.slice(0);
    try {
      const resp = await fetch('/api/v1/tts/speak', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      if (!resp.ok) return null;
      const buf = await resp.arrayBuffer();
      ttsCacheRef.current.set(text, buf);
      return buf.slice(0);
    } catch {
      return null;
    }
  };

  const triggerDownload = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    setRecordedVideoUrl((old) => {
      if (old) URL.revokeObjectURL(old);
      return url;
    });
    setRecordedFileName(filename);
    const a = document.createElement('a');
    a.style.display = 'none';
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      if (a.parentNode) a.parentNode.removeChild(a);
    }, 1000);
  };

  const stopRecordingIfActive = () => {
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try {
        recorderRef.current.requestData();
      } catch {
        // ignore
      }
      recorderRef.current.stop();
    }
    setTimeout(() => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    }, 400);
    setRecording(false);
  };

  const stopTour = () => {
    setActive(false);
    setPaused(false);
    executedStepRef.current = -1;
    stopCurrentAudio();
    stopRecordingIfActive();
    setTtsStatus('');
  };

  const startTour = async (withRecording: boolean) => {
    const { dest } = ensureAudioGraph();
    setTtsStatus('Preparing 6.5-minute female voice narration cache...');

    await fetchTtsBuffer(steps[0].subtitle);
    fetchTtsBuffer(steps[1].subtitle).catch(() => {});

    if (withRecording) {
      try {
        const displayStream = await navigator.mediaDevices.getDisplayMedia({
          video: { frameRate: 15 } as any,
          audio: false,
          preferCurrentTab: true,
          selfBrowserSurface: 'include',
        } as any);
        streamRef.current = displayStream;
        chunksRef.current = [];

        const combinedStream = new MediaStream([
          ...displayStream.getVideoTracks(),
          ...dest.stream.getAudioTracks(),
        ]);

        const candidates = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];
        const supported = candidates.find((m) => MediaRecorder.isTypeSupported(m));
        const rec = supported ? new MediaRecorder(combinedStream, { mimeType: supported }) : new MediaRecorder(combinedStream);

        rec.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
        };
        rec.onstop = () => {
          if (chunksRef.current.length > 0) {
            const blob = new Blob(chunksRef.current, { type: supported || 'video/webm' });
            const fname = `ap-guardian-ai-full-demo-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.webm`;
            triggerDownload(blob, fname);
            setTtsStatus('Full demo video saved! Click Download Recorded Video if needed.');
          }
        };
        displayStream.getVideoTracks()[0]?.addEventListener('ended', () => {
          stopTour();
        });
        rec.start(1000);
        recorderRef.current = rec;
        setRecording(true);
      } catch (err: any) {
        setTtsStatus('');
        if (err?.name !== 'NotAllowedError' && err?.name !== 'AbortError') {
          alert(`Recording could not start: ${err?.message || err}`);
        }
        return;
      }
    }

    setTtsStatus('');
    executedStepRef.current = -1;
    stepIdxRef.current = 0;
    secondsLeftRef.current = steps[0].minSec;
    setStepIdx(0);
    setSecondsLeft(steps[0].minSec);
    setStepElapsedSec(0);
    setElapsedTotalSec(0);
    setPaused(false);
    setActive(true);
  };

  const playFemaleNarration = async (text: string) => {
    stopCurrentAudio();
    if (!voiceEnabled) return;

    audioPlayingRef.current = true;
    audioStartedAtRef.current = Date.now();
    try {
      const arrayBuf = await fetchTtsBuffer(text);
      if (!arrayBuf) throw new Error('TTS unavailable');
      const { ctx, dest } = ensureAudioGraph();
      const audioBuf = await ctx.decodeAudioData(arrayBuf);
      const src = ctx.createBufferSource();
      src.buffer = audioBuf;
      src.connect(ctx.destination);
      src.connect(dest);
      src.onended = () => {
        audioPlayingRef.current = false;
      };
      currentSourceRef.current = src;
      src.start(0);
    } catch {
      audioPlayingRef.current = false;
    }
  };

  useEffect(() => {
    if (!active) return;
    if (executedStepRef.current === stepIdx) return;
    executedStepRef.current = stepIdx;
    stepIdxRef.current = stepIdx;

    const s = steps[stepIdx];
    secondsLeftRef.current = s.minSec;
    setSecondsLeft(s.minSec);
    setStepElapsedSec(0);
    navigate(s.route);
    playFemaleNarration(s.subtitle);

    if (stepIdx + 1 < steps.length) {
      fetchTtsBuffer(steps[stepIdx + 1].subtitle).catch(() => {});
    }
    if (s.action) {
      s.action().catch(() => {});
    }
  }, [active, stepIdx, voiceEnabled]);

  useEffect(() => {
    if (!active || paused) return;
    const secTimer = setInterval(() => {
      setElapsedTotalSec((e) => e + 1);
      setStepElapsedSec((se) => se + 1);
      if (secondsLeftRef.current > 1) {
        secondsLeftRef.current -= 1;
        setSecondsLeft(secondsLeftRef.current);
        return;
      }
      secondsLeftRef.current = 0;
      setSecondsLeft(0);
      const elapsedAudioSec = (Date.now() - audioStartedAtRef.current) / 1000;
      if (voiceEnabled && audioPlayingRef.current && elapsedAudioSec < 55) {
        return;
      }
      const nextIdx = stepIdxRef.current + 1;
      if (nextIdx < steps.length) {
        stepIdxRef.current = nextIdx;
        setStepIdx(nextIdx);
      } else {
        stopTour();
      }
    }, 1000);

    const pulseTimer = setInterval(() => {
      setPulseTick((t) => (t + 1) % 4);
    }, 250);

    return () => {
      clearInterval(secTimer);
      clearInterval(pulseTimer);
    };
  }, [active, paused, voiceEnabled]);

  const togglePause = () => {
    setPaused((p) => {
      const next = !p;
      if (audioCtxRef.current) {
        if (next) audioCtxRef.current.suspend().catch(() => {});
        else audioCtxRef.current.resume().catch(() => {});
      }
      return next;
    });
  };

  const goToStep = (idx: number) => {
    const bounded = Math.max(0, Math.min(steps.length - 1, idx));
    executedStepRef.current = -1;
    stepIdxRef.current = bounded;
    stopCurrentAudio();
    setStepIdx(bounded);
  };

  return (
    <DemoPresenterContext.Provider
      value={{
        active,
        paused,
        recording,
        voiceEnabled,
        selectedVoiceName,
        availableVoices,
        stepIdx,
        secondsLeft,
        stepElapsedSec,
        elapsedTotalSec,
        pulseTick,
        steps,
        lastResult,
        lastCompare,
        recordedVideoUrl,
        recordedFileName,
        ttsStatus,
        setVoiceEnabled,
        setSelectedVoiceName,
        startTour,
        stopTour,
        togglePause,
        goToStep,
      }}
    >
      {children}
    </DemoPresenterContext.Provider>
  );
};
