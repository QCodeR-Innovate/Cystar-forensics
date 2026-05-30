"use client";

import React, { useState, useEffect, useRef } from "react";
import { Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from "recharts";
import { ShieldAlert, ShieldCheck, Fingerprint, ScanEye, FileCode2, AlignLeft, QrCode } from "lucide-react";

interface ForensicDetails {
  score: number;
  reason: string;
}

interface AnalysisResult {
  status: string;
  file_name: string;
  global_score: number;
  verdict: "Genuine" | "Suspicious" | "Likely Forged";
  original_file_url: string;
  heatmap_file_url: string;
  details: {
    metadata: ForensicDetails;
    visual_forensics: ForensicDetails;
    deepfake_detection: ForensicDetails;
    text_layout: ForensicDetails;
    security_features?: ForensicDetails;
  };
  explanation: string;
  error?: string;
}

export default function ForensicDashboard() {
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<"IDLE" | "PENDING" | "PROCESSING" | "SUCCESS" | "FAILED">("IDLE");
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeLens, setActiveLens] = useState<"original" | "ela">("original");

  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    };
  }, []);

  const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); setIsDragging(true); };
  const handleDragLeave = () => setIsDragging(false);
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) validateAndSetFile(e.dataTransfer.files[0]);
  };
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) validateAndSetFile(e.target.files[0]);
  };

  const validateAndSetFile = (selectedFile: File) => {
    setError(null);
    const validExtensions = ["image/jpeg", "image/jpg", "image/png", "application/pdf"];
    if (!validExtensions.includes(selectedFile.type)) {
      setError("Unsupported format. Please upload JPG, PNG, or PDF.");
      return;
    }
    setFile(selectedFile);
    setResult(null);
    setStatus("IDLE");
  };

  const runForensicAnalysis = async () => {
    if (!file) return;
    setError(null);
    setStatus("PENDING");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/api/documents/analyze`, { method: "POST", body: formData });
      if (!res.ok) throw new Error("Gateway execution dropped.");
      const data = await res.json();
      setJobId(data.job_id);
      pollJobStatus(data.job_id);
    } catch (err: any) {
      setError(err.message || "Failed communication with forensic core.");
      setStatus("FAILED");
    }
  };

  const pollJobStatus = (id: string) => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    pollIntervalRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}/api/documents/${id}/result`);
        if (!res.ok) throw new Error("Network drop during polling.");
        const data: AnalysisResult = await res.json();
        
        if (data.status === "PROCESSING") setStatus("PROCESSING");
        else if (data.status === "SUCCESS") {
          setResult(data);
          setStatus("SUCCESS");
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        } else if (data.status === "FAILED") {
          setError(data.error || "Pipeline crashed.");
          setStatus("FAILED");
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        }
      } catch (err: any) {
        setError(err.message || "Error tracking updates.");
        setStatus("FAILED");
        if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
      }
    }, 1500);
  };

  const getVerdictStyles = (verdict: string) => {
    if (verdict === "Genuine") return { bg: "bg-emerald-950/30", text: "text-emerald-400", border: "border-emerald-500/30", icon: <ShieldCheck className="w-8 h-8 text-emerald-400"/> };
    if (verdict === "Suspicious") return { bg: "bg-amber-950/30", text: "text-amber-400", border: "border-amber-500/30", icon: <ShieldAlert className="w-8 h-8 text-amber-400"/> };
    return { bg: "bg-rose-950/30", text: "text-rose-400", border: "border-rose-500/30", icon: <Fingerprint className="w-8 h-8 text-rose-400"/> };
  };

  // Maps backend dictionary into an array for the Recharts Radar graph
  const generateRadarData = () => {
    if (!result) return [];
    return [
      { subject: "Deepfake / AI", score: result.details.deepfake_detection.score },
      { subject: "ELA Matrix", score: result.details.visual_forensics.score },
      { subject: "Layout Variance", score: result.details.text_layout.score },
      { subject: "Metadata Traces", score: result.details.metadata.score },
      { subject: "Security / QR", score: result.details.security_features?.score || 0 }
    ];
  };

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 font-sans p-4 md:p-8">
      <div className="max-w-7xl mx-auto space-y-8">
        
        <header className="border-b border-zinc-800 pb-6">
          <h1 className="text-3xl font-black tracking-tighter text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-cyan-400">CYSTAR FORENSIC CORE</h1>
          <p className="text-zinc-400 text-sm mt-1 font-medium">Multi-Layer Diagnostic Pipeline & Verification Engine</p>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          
          {/* UPLOAD PANEL */}
          <section className="lg:col-span-4 space-y-6">
            <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl">
              <h2 className="text-sm uppercase tracking-widest text-zinc-500 font-bold mb-4 flex items-center gap-2">
                <ScanEye className="w-4 h-4"/> Asset Ingestion
              </h2>
              
              <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                className={`border-2 border-dashed rounded-xl p-8 text-center transition-all relative cursor-pointer flex flex-col items-center justify-center min-h-[200px] ${
                  isDragging ? "border-indigo-500 bg-indigo-950/20" : "border-zinc-700 hover:border-zinc-500 bg-zinc-950/50"
                }`}
              >
                <input type="file" className="absolute inset-0 w-full h-full opacity-0 cursor-pointer" onChange={handleFileChange} accept=".jpg,.jpeg,.png,.pdf" />
                <FileCode2 className={`w-12 h-12 mb-3 ${file ? "text-indigo-400" : "text-zinc-600"}`} />
                <p className="text-sm font-semibold text-zinc-300">{file ? file.name : "Drag target file here"}</p>
                <p className="text-xs text-zinc-500 mt-2">Supports JPG, PNG, PDF (Max 10MB)</p>
              </div>

              {error && <div className="mt-4 p-3 bg-rose-950/50 border border-rose-500/30 rounded-lg text-xs text-rose-400 font-mono">⚠ {error}</div>}

              <button
                onClick={runForensicAnalysis}
                disabled={!file || status === "PENDING" || status === "PROCESSING"}
                className="w-full mt-6 bg-indigo-600 hover:bg-indigo-500 disabled:bg-zinc-800 text-white disabled:text-zinc-500 font-bold py-3 px-4 rounded-xl transition duration-200 shadow-lg shadow-indigo-900/20 text-sm uppercase tracking-wider"
              >
                {status === "IDLE" || status === "SUCCESS" || status === "FAILED" ? "Initialize Pipeline" : "Processing Vectors..."}
              </button>
            </div>

            {(status === "PENDING" || status === "PROCESSING") && (
              <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 space-y-4 animate-pulse">
                <div className="flex justify-between items-center text-xs font-mono text-indigo-400">
                  <span>{status === "PENDING" ? "UPLOADING ASSET..." : "ANALYZING TENSORS..."}</span>
                  <span>ID: {jobId?.slice(0,8)}</span>
                </div>
                <div className="w-full bg-zinc-800 rounded-full h-1">
                  <div className="bg-indigo-500 h-1 rounded-full transition-all duration-500" style={{ width: status === "PENDING" ? "30%" : "75%" }}></div>
                </div>
              </div>
            )}
          </section>

          {/* DASHBOARD PANEL */}
          <section className="lg:col-span-8">
            {status === "SUCCESS" && result ? (
              <div className="space-y-6">
                
                {/* 1. Global Verdict Header */}
                {(() => {
                  const styles = getVerdictStyles(result.verdict);
                  return (
                    <div className={`border rounded-2xl p-6 ${styles.bg} ${styles.border} flex items-center justify-between shadow-2xl`}>
                      <div className="flex items-center gap-4">
                        {styles.icon}
                        <div>
                          <h3 className={`text-3xl font-black uppercase tracking-tight ${styles.text}`}>{result.verdict}</h3>
                          <p className="text-xs text-zinc-400 font-mono mt-1">TOKEN: {jobId}</p>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className={`text-4xl font-black ${styles.text}`}>{result.global_score}</div>
                        <div className="text-[10px] text-zinc-400 font-bold uppercase tracking-widest mt-1">Fraud Index</div>
                      </div>
                    </div>
                  );
                })()}

                {/* 2. Interactive Analysis Lenses & Radar */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  
                  {/* Visual Lens Toggle */}
                  <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-4 flex flex-col">
                    <div className="flex justify-between items-center mb-4">
                      <span className="text-xs font-bold text-zinc-400 uppercase tracking-wider flex items-center gap-2"><ScanEye className="w-4 h-4"/> Forensic Lens</span>
                      <div className="flex bg-zinc-950 rounded-lg p-1 border border-zinc-800">
                        <button onClick={() => setActiveLens("original")} className={`text-xs px-3 py-1 rounded-md font-medium transition ${activeLens === "original" ? "bg-zinc-800 text-white" : "text-zinc-500"}`}>Source</button>
                        <button onClick={() => setActiveLens("ela")} className={`text-xs px-3 py-1 rounded-md font-medium transition ${activeLens === "ela" ? "bg-indigo-900 text-indigo-300" : "text-zinc-500"}`}>ELA Heatmap</button>
                      </div>
                    </div>
                    <div className="flex-1 bg-zinc-950 border border-zinc-800 rounded-xl overflow-hidden relative flex items-center justify-center min-h-[250px]">
                      {activeLens === "original" ? (
                        <img src={`${API_BASE}${result.original_file_url}`} alt="Source" className="max-w-full max-h-[300px] object-contain" />
                      ) : (
                        <img src={`${API_BASE}${result.heatmap_file_url}`} alt="ELA" className="max-w-full max-h-[300px] object-contain filter brightness-125 contrast-150" />
                      )}
                    </div>
                  </div>

                  {/* Multi-Vector Radar Chart */}
                  <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-4">
                    <span className="text-xs font-bold text-zinc-400 uppercase tracking-wider mb-2 block">Diagnostic Vector Mapping</span>
                    <div className="h-[250px] w-full mt-4">
                      <ResponsiveContainer width="100%" height="100%">
                        <RadarChart cx="50%" cy="50%" outerRadius="70%" data={generateRadarData()}>
                          <PolarGrid stroke="#3f3f46" />
                          <PolarAngleAxis dataKey="subject" tick={{ fill: '#a1a1aa', fontSize: 10 }} />
                          <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
                          <Radar name="Anomaly Score" dataKey="score" stroke="#6366f1" fill="#6366f1" fillOpacity={0.4} />
                          <Tooltip contentStyle={{ backgroundColor: '#18181b', border: '1px solid #27272a', borderRadius: '8px', fontSize: '12px' }} />
                        </RadarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>

                {/* 3. Detailed Metrics Grid */}
                <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                  {[
                    { label: "AI Synth", val: result.details.deepfake_detection.score },
                    { label: "ELA Matrix", val: result.details.visual_forensics.score },
                    { label: "Font Layout", val: result.details.text_layout.score },
                    { label: "Metadata", val: result.details.metadata.score },
                    { label: "Crypto QR", val: result.details.security_features?.score || 0 }
                  ].map((metric, i) => (
                    <div key={i} className="bg-zinc-900 border border-zinc-800 rounded-xl p-3 text-center">
                      <div className="text-[10px] text-zinc-500 uppercase font-bold tracking-widest">{metric.label}</div>
                      <div className={`text-xl font-black mt-1 ${metric.val > 50 ? "text-rose-400" : metric.val > 20 ? "text-amber-400" : "text-emerald-400"}`}>
                        {metric.val}%
                      </div>
                    </div>
                  ))}
                </div>

                {/* 4. Executive Narrative Block */}
                <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-xl">
                  <h4 className="text-xs font-bold text-zinc-400 uppercase tracking-widest mb-3 flex items-center gap-2">
                    <AlignLeft className="w-4 h-4"/> System Narrative Summary
                  </h4>
                  <p className="text-sm text-zinc-300 leading-relaxed font-medium">
                    {result.explanation}
                  </p>
                </div>

              </div>
            ) : (
              <div className="bg-zinc-900/30 border border-zinc-800 border-dashed rounded-2xl h-full min-h-[500px] flex flex-col items-center justify-center text-center p-6 text-zinc-600">
                <ShieldCheck className="w-16 h-16 mb-4 opacity-20" />
                <h3 className="text-sm font-bold text-zinc-500 uppercase tracking-widest">Awaiting Transmission</h3>
                <p className="text-xs mt-2 max-w-sm">Ingest a document payload to engage the 5-layer vector analysis and cryptographic routing engine.</p>
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}