"use client";

import React, { useState, useEffect, useRef } from "react";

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

  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

  // Clean up polling interval loops on component unmount
  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    };
  }, []);

  // Handler for drag and drop interactions
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (selectedFile: File) => {
    setError(null);
    const validExtensions = ["image/jpeg", "image/jpg", "image/png"];
    if (!validExtensions.includes(selectedFile.type)) {
      setError("Unsupported file asset format. Please upload a standard JPG, JPEG, or PNG document.");
      return;
    }
    if (selectedFile.size > 5 * 1024 * 1024) {
      setError("File dimensions exceed security boundary layer limits (Max 5MB).");
      return;
    }
    setFile(selectedFile);
    setResult(null);
    setStatus("IDLE");
  };

  // Submits image to FastAPI endpoint and begins async long-polling
  const runForensicAnalysis = async () => {
    if (!file) return;

    setError(null);
    setStatus("PENDING");
    
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/api/documents/analyze`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Gateway dropped file transit initialization execution.");
      }

      const data = await res.json();
      setJobId(data.job_id);
      
      // Start polling the backend job ID status loop
      pollJobStatus(data.job_id);
    } catch (err: any) {
      setError(err.message || "Unable to establish communication with the forensic core API.");
      setStatus("FAILED");
    }
  };

  const pollJobStatus = (id: string) => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);

    pollIntervalRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}/api/documents/${id}/result`);
        if (!res.ok) throw new Error("Status polling route encountered an internal network drop.");
        
        const data: AnalysisResult = await res.json();
        
        if (data.status === "PROCESSING") {
          setStatus("PROCESSING");
        } else if (data.status === "SUCCESS") {
          setResult(data);
          setStatus("SUCCESS");
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        } else if (data.status === "FAILED") {
          setError(data.error || "Analysis pipeline crashed down loop.");
          setStatus("FAILED");
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        }
      } catch (err: any) {
        setError(err.message || "Error sync-tracking background execution task updates.");
        setStatus("FAILED");
        if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
      }
    }, 1500); // Poll status index every 1.5 seconds
  };

  // Utility to determine color tags based on categorical forensic verdicts
  const getVerdictStyles = (verdict: string) => {
    if (verdict === "Genuine") return { bg: "bg-emerald-950/40", text: "text-emerald-400", border: "border-emerald-500/30" };
    if (verdict === "Suspicious") return { bg: "bg-amber-950/40", text: "text-amber-400", border: "border-amber-500/30" };
    return { bg: "bg-rose-950/40", text: "text-rose-400", border: "border-rose-500/30" };
  };

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 font-sans p-6 md:p-12">
      <div className="max-w-7xl mx-auto space-y-10">
        
        {/* Header Block */}
        <header className="border-b border-zinc-800 pb-6 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-zinc-100">Document Forensic Analysis Engine</h1>
            <p className="text-zinc-400 mt-1">Multi-modal deepfake detection and localized pixel anomaly matrix verification portal</p>
          </div>
          <div className="text-xs font-mono px-3 py-1.5 bg-zinc-900 border border-zinc-800 rounded-md text-zinc-400">
            System Status: Operational
          </div>
        </header>

        {/* Dashboard Grid Workspace */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          
          {/* LEFT WORKING CONTROLS: Upload and Input Zone */}
          <section className="lg:col-span-5 space-y-6">
            <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 shadow-xl space-y-4">
              <h2 className="text-lg font-semibold text-zinc-200">Ingest Document Asset</h2>
              
              {/* Native Drag and Drop Interface Box */}
              <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                className={`border-2 border-dashed rounded-xl p-8 text-center transition-colors relative cursor-pointer ${
                  isDragging ? "border-indigo-500 bg-indigo-950/20" : "border-zinc-700 hover:border-zinc-500 bg-zinc-950/40"
                }`}
              >
                <input
                  type="file"
                  id="doc-upload"
                  className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                  onChange={handleFileChange}
                  accept=".jpg,.jpeg,.png"
                />
                <div className="space-y-3">
                  <div className="text-zinc-400 text-3xl">🗂️</div>
                  <p className="text-sm font-medium text-zinc-300">
                    {file ? file.name : "Drag & drop file here or click to browse"}
                  </p>
                  <p className="text-xs text-zinc-500">Supports JPEG, JPG, PNG up to 5MB dimensions</p>
                </div>
              </div>

              {error && (
                <div className="p-3 bg-rose-950/50 border border-rose-500/30 rounded-lg text-sm text-rose-400 font-medium">
                  ⚠️ {error}
                </div>
              )}

              <button
                onClick={runForensicAnalysis}
                disabled={!file || status === "PENDING" || status === "PROCESSING"}
                className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:bg-zinc-800 text-white disabled:text-zinc-500 font-semibold py-3 px-4 rounded-xl transition duration-200 shadow-lg shadow-indigo-600/10"
              >
                {status === "PENDING" && "Initializing Target Asset..."}
                {status === "PROCESSING" && "Running Neural Matrices Core..."}
                {status === "IDLE" && "Launch Analysis Sequence"}
                {status === "SUCCESS" && "Re-run Analysis Sequence"}
                {status === "FAILED" && "Retry Forensic Deployment"}
              </button>
            </div>

            {/* Tracking Real-time Progress State Cards */}
            {(status === "PENDING" || status === "PROCESSING") && (
              <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 space-y-4 animate-pulse">
                <div className="flex justify-between items-center text-sm">
                  <span className="font-medium text-indigo-400">
                    {status === "PENDING" ? "Uploading asset to runtime directory..." : "Executing pipeline algorithms..."}
                  </span>
                  <span className="font-mono text-zinc-500 text-xs">Job Token: {jobId?.slice(0,8)}...</span>
                </div>
                <div className="w-full bg-zinc-800 rounded-full h-2 overflow-hidden">
                  <div
                    className="bg-indigo-500 h-2 rounded-full transition-all duration-500"
                    style={{ width: status === "PENDING" ? "30%" : "70%" }}
                  ></div>
                </div>
                <p className="text-xs text-zinc-500 italic">
                  {status === "PROCESSING" 
                    ? "Evaluating matrix compression variations, font baselines, and running Vision Transformers..." 
                    : "Writing standard multi-part byte arrays safely onto target server directory allocations..."}
                </p>
              </div>
            )}
          </section>

          {/* RIGHT PANELS WORKSPACE: Forensic Artifact Outputs */}
          <section className="lg:col-span-7">
            {status === "SUCCESS" && result ? (
              <div className="space-y-8">
                
                {/* Meta Scores Aggregator Card */}
                {(() => {
                  const styles = getVerdictStyles(result.verdict);
                  return (
                    <div className={`border rounded-xl p-6 ${styles.bg} ${styles.border} flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 shadow-xl`}>
                      <div className="space-y-1">
                        <span className="text-xs uppercase font-bold tracking-wider text-zinc-400">System Analysis Report</span>
                        <h3 className={`text-2xl font-black ${styles.text}`}>{result.verdict}</h3>
                        <p className="text-sm text-zinc-300 font-medium">Document ID Token: <span className="font-mono text-zinc-400">{jobId}</span></p>
                      </div>
                      <div className="text-center sm:text-right bg-zinc-950/60 py-3 px-6 border border-zinc-800 rounded-xl min-w-[120px]">
                        <div className={`text-3xl font-black ${styles.text}`}>{result.global_score}</div>
                        <div className="text-[10px] text-zinc-400 font-mono mt-0.5">FRAUD MATRIX INDEX</div>
                      </div>
                    </div>
                  );
                })()}

                {/* Sub-module metrics grid evaluation view */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {[
                    { label: "Deepfake Detection Core", key: "deepfake_detection", icon: "🧠" },
                    { label: "Visual ELA Pixel Compression", key: "visual_forensics", icon: "📷" },
                    { label: "EXIF Structure Metadata", key: "metadata", icon: "📝" },
                    { label: "Text Font Layout Alignments", key: "text_layout", icon: "📏" }
                  ].map((module) => {
                    const data = (result.details as any)[module.key] as ForensicDetails;
                    const isHighRisk = data.score > 50;
                    return (
                      <div key={module.key} className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 flex flex-col justify-between space-y-3">
                        <div className="flex justify-between items-start">
                          <span className="text-sm font-semibold text-zinc-300 flex items-center gap-2">
                            <span>{module.icon}</span> {module.label}
                          </span>
                          <span className={`text-xs font-mono px-2 py-0.5 rounded-md font-bold ${
                            data.score > 60 ? "bg-rose-950 text-rose-400" : data.score > 25 ? "bg-amber-950 text-amber-400" : "bg-emerald-950 text-emerald-400"
                          }`}>
                            Score: {data.score}
                          </span>
                        </div>
                        <p className="text-xs text-zinc-400 leading-relaxed">{data.reason}</p>
                      </div>
                    );
                  })}
                </div>

                {/* Explainable AI Narrative Review Block */}
                <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 space-y-3 shadow-xl">
                  <h4 className="text-sm font-bold text-zinc-300 flex items-center gap-2 uppercase tracking-wide">
                    <span>🤖</span> Forensic Specialist Narrative Review
                  </h4>
                  <div className="text-sm text-zinc-300 leading-relaxed space-y-3 whitespace-pre-wrap font-medium">
                    {result.explanation}
                  </div>
                </div>

                {/* Imagery comparison views */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 space-y-2">
                    <span className="text-xs font-mono text-zinc-400">Source Verification Asset</span>
                    <div className="bg-zinc-950 border border-zinc-800 rounded-lg overflow-hidden aspect-[4/3] relative flex items-center justify-center p-2">
                      <img
                        src={`${API_BASE}${result.original_file_url}`}
                        alt="Original Asset Source"
                        className="max-w-full max-h-full object-contain"
                      />
                    </div>
                  </div>

                  <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 space-y-2">
                    <span className="text-xs font-mono text-zinc-400">Error Level Analysis (ELA) Heatmap</span>
                    <div className="bg-zinc-950 border border-zinc-800 rounded-lg overflow-hidden aspect-[4/3] relative flex items-center justify-center p-2">
                      {result.heatmap_file_url ? (
                        <img
                          src={`${API_BASE}${result.heatmap_file_url}`}
                          alt="Forensic Compression Heatmap Map"
                          className="max-w-full max-h-full object-contain filter brightness-125 contrast-125"
                        />
                      ) : (
                        <span className="text-xs text-zinc-500">Heatmap visualization bypass metrics.</span>
                      )}
                    </div>
                  </div>
                </div>

              </div>
            ) : (
              <div className="bg-zinc-900/40 border border-zinc-800 border-dashed rounded-xl h-[480px] flex flex-col items-center justify-center text-center p-6 text-zinc-500">
                <div className="text-4xl mb-3">🔍</div>
                <h3 className="text-sm font-semibold text-zinc-400">Forensic Workspace Standby</h3>
                <p className="text-xs text-zinc-500 max-w-xs mt-1">
                  Ingest a professional identifier credential or structural file sequence to deploy the multi-module validation algorithms.
                </p>
              </div>
            )}
          </section>

        </div>
      </div>
    </main>
  );
}