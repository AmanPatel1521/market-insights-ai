'use client';

import { useState, DragEvent, ClipboardEvent, useEffect, useCallback } from 'react';
import { formatMarketPrice, displaySymbol } from '@/lib/marketSymbols';
import { chartSource, providerNotice, type ChartForecast } from '@/lib/chartForecast';
import Image from 'next/image';
import NextLink from 'next/link';
import {
  Box, Button, CircularProgress, Typography, Alert,
  ThemeProvider, CssBaseline, IconButton, Tooltip,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import CloudUploadIcon from '@mui/icons-material/CloudUpload';
import AutoGraphIcon from '@mui/icons-material/AutoGraph';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import RemoveIcon from '@mui/icons-material/Remove';
import ContentPasteIcon from '@mui/icons-material/ContentPaste';
import theme from '@/components/theme';

/** Maximum upload size — enforced client-side before sending to server */
const MAX_FILE_SIZE_MB = 10;
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

function PriceLine({ label, value, accent }: { label: string; value: string; accent: string }) {
  return (
    <Box
      sx={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        px: 2.5, py: 1.75,
        borderRadius: '10px',
        background: `${accent}14`,
        border: `1px solid ${accent}33`,
      }}
    >
      <Typography variant="body2" sx={{ color: '#94A3B8', fontWeight: 500 }}>{label}</Typography>
      <Typography
        variant="body1"
        sx={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, color: accent, fontSize: '1rem' }}
      >
        {value}
      </Typography>
    </Box>
  );
}

export default function PredictPage() {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [prediction, setPrediction] = useState<ChartForecast | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  // Cleanup object URLs to prevent memory leaks — single revocation on cleanup
  useEffect(() => {
    if (!file) { setPreviewUrl(null); return; }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const handlePredict = useCallback(async (fileToPredict: File, signal: AbortSignal) => {
    setLoading(true);
    setError(null);
    setPrediction(null);

    const formData = new FormData();
    formData.append('file', fileToPredict);

    try {
      const res = await fetch(`${API_URL}/api/predict_from_image`, {
        method: 'POST',
        body: formData,
        signal,
      });
      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || 'Failed to get prediction');
      }
      const data = await res.json();
      if (!signal.aborted) setPrediction(data);
    } catch (err) {
      if (!signal.aborted) setError(err instanceof Error ? err.message : 'An unknown error occurred');
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, []); // no external deps — uses only stable setters

  useEffect(() => {
    if (!file) return;
    const controller = new AbortController();
    handlePredict(file, controller.signal);
    return () => controller.abort();
  }, [file, handlePredict]); // handlePredict is stable (useCallback)

  const handleFileChange = (selectedFile: File) => {
    setPrediction(null);
    setFile(null);
    setLoading(false);
    if (!['image/png','image/jpeg','image/webp'].includes(selectedFile.type)) {
      setError('Use a PNG, JPEG or WebP chart.');
      return;
    }
    if (selectedFile.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setError(`File too large. Maximum size is ${MAX_FILE_SIZE_MB}MB.`);
      return;
    }
    setError(null);
    setFile(selectedFile);
  };

  const handleDragEnter = (e: DragEvent<HTMLDivElement>) => { e.preventDefault(); e.stopPropagation(); setIsDragging(true); };
  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => { e.preventDefault(); e.stopPropagation(); setIsDragging(false); };
  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault(); e.stopPropagation(); setIsDragging(false);
    if (e.dataTransfer.files?.[0]) handleFileChange(e.dataTransfer.files[0]);
  };
  const handlePaste = (e: ClipboardEvent<HTMLDivElement>) => {
    for (const item of e.clipboardData.items) {
      if (item.type.startsWith('image/')) {
        const blob = item.getAsFile();
        if (blob) { handleFileChange(blob as File); break; }
      }
    }
  };

  const isLong = prediction?.prediction === 'Long';
  const isHold = prediction?.prediction === 'Hold';
  const notice = providerNotice(prediction?.gemini_status);
  const pasteImage = async () => {
    try {
      for (const item of await navigator.clipboard.read()) {
        const type = item.types.find(mime => mime.startsWith('image/'));
        if (!type) continue;
        handleFileChange(new File([await item.getType(type)], 'clipboard.png', { type }));
        return;
      }
      setError('No image found on the clipboard.');
    } catch {
      setError('Clipboard access unavailable. Paste into the upload area or choose a file.');
    }
  };
  const pnl = prediction?.entry_price && prediction?.exit_price
    ? ((prediction.exit_price - prediction.entry_price) / prediction.entry_price * 100).toFixed(2)
    : null;

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      {/* Ambient background */}
      <Box className="ambient-bg">
        <Box className="ambient-blob ambient-blob-1" />
        <Box className="ambient-blob ambient-blob-2" />
        <Box className="ambient-blob ambient-blob-3" />
      </Box>

      {/* Header */}
      <Box
        component="header"
        sx={{
          position: 'sticky', top: 0, zIndex: 100,
          backdropFilter: 'blur(24px)', WebkitBackdropFilter: 'blur(24px)',
          background: 'rgba(8, 12, 20, 0.85)',
          borderBottom: '1px solid rgba(59, 130, 246, 0.1)',
        }}
      >
        <Box sx={{ maxWidth: 1440, mx: 'auto', px: { xs: 2, md: 4 }, py: 2, display: 'flex', alignItems: 'center', gap: 2 }}>
          <Tooltip title="Back to Market">
            <IconButton
              component={NextLink}
              href="/markets"
              aria-label="Back to Market"
              sx={{
                color: '#64748B', borderRadius: '10px', border: '1px solid rgba(59,130,246,0.15)',
                '&:hover': { color: '#3B82F6', background: 'rgba(59,130,246,0.08)', borderColor: 'rgba(59,130,246,0.35)' },
              }}
            >
              <ArrowBackIcon sx={{ fontSize: 20 }} />
            </IconButton>
          </Tooltip>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            <Box
              sx={{
                width: 36, height: 36, borderRadius: '10px',
                background: 'linear-gradient(135deg, #F97316 0%, #EA580C 100%)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                boxShadow: '0 0 16px rgba(249, 115, 22, 0.25)',
              }}
            >
              <AutoGraphIcon sx={{ color: 'white', fontSize: 20 }} />
            </Box>
            <Box>
              <Typography variant="h6" sx={{ fontWeight: 700, color: '#F1F5F9', lineHeight: 1.1, fontSize: '1rem' }}>
                AI Chart Prediction
              </Typography>
              <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.65rem', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                Market Insights
              </Typography>
            </Box>
          </Box>
        </Box>
      </Box>

      {/* Main */}
      <Box
        component="main"
        sx={{
          maxWidth: 1440, mx: 'auto', px: { xs: 2, md: 4 }, py: { xs: 3, md: 6 },
          position: 'relative', zIndex: 1,
        }}
      >
        {/* Hero */}
        <Box sx={{ textAlign: 'center', mb: { xs: 5, md: 7 } }}>
          <Typography
            variant="h3"
            component="h1"
            sx={{
              fontWeight: 800, letterSpacing: '-0.03em',
              fontSize: { xs: '1.75rem', md: '2.5rem' },
              color: '#F1F5F9', lineHeight: 1.15, mb: 1.5,
            }}
          >
            Upload a Chart,{' '}
            <Box
              component="span"
              sx={{
                background: 'linear-gradient(135deg, #F97316 0%, #FBBF24 100%)',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
              }}
            >
              Get AI Insight
            </Box>
          </Typography>
          <Typography variant="body1" sx={{ color: '#64748B', maxWidth: 520, mx: 'auto' }}>
            Chart analysis and five-session market forecasts
          </Typography>
        </Box>

        {/* Upload zone + Results */}
        <Box sx={{ display: 'flex', flexDirection: { xs: 'column', lg: 'row' }, gap: 4, alignItems: 'flex-start', justifyContent: 'center' }}>

          {/* Upload zone */}
          <Box sx={{ flex: '1 1 0', maxWidth: { lg: 640 }, width: '100%' }}>
            <Box
              onDragEnter={handleDragEnter}
              onDragOver={handleDragEnter}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onPaste={handlePaste}
              tabIndex={0}
              role="region"
              aria-label="Chart image upload zone"
              sx={{
                p: { xs: 4, md: 6 },
                borderRadius: '20px',
                border: `2px dashed ${isDragging ? 'rgba(249, 115, 22, 0.6)' : 'rgba(59, 130, 246, 0.2)'}`,
                background: isDragging
                  ? 'rgba(249, 115, 22, 0.05)'
                  : 'rgba(13, 21, 38, 0.7)',
                backdropFilter: 'blur(20px)',
                textAlign: 'center',
                transition: 'all 250ms cubic-bezier(0.16, 1, 0.3, 1)',
                cursor: 'default',
                outline: 'none',
                '&:focus-visible': {
                  borderColor: 'rgba(249, 115, 22, 0.5)',
                  boxShadow: '0 0 0 3px rgba(249, 115, 22, 0.15)',
                },
              }}
            >
              {/* Icon */}
              <Box
                sx={{
                  width: 72, height: 72, mx: 'auto', mb: 3,
                  borderRadius: '20px',
                  background: isDragging
                    ? 'linear-gradient(135deg, rgba(249,115,22,0.25) 0%, rgba(234,88,12,0.15) 100%)'
                    : 'linear-gradient(135deg, rgba(37,99,235,0.2) 0%, rgba(14,165,233,0.1) 100%)',
                  border: `1px solid ${isDragging ? 'rgba(249,115,22,0.3)' : 'rgba(59,130,246,0.2)'}`,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  transition: 'all 250ms ease',
                }}
              >
                <CloudUploadIcon sx={{ fontSize: 32, color: isDragging ? '#F97316' : '#3B82F6' }} />
              </Box>

              <Typography variant="h6" sx={{ fontWeight: 700, color: '#F1F5F9', mb: 1 }}>
                {isDragging ? 'Drop your chart here' : 'Drop, paste, or upload a chart'}
              </Typography>
              <Typography variant="body2" sx={{ color: '#64748B', mb: 3, maxWidth: 340, mx: 'auto' }}>
                Drag &amp; drop a stock chart image, paste it from clipboard (Ctrl+V), or click Upload to select a file.
              </Typography>

              <Box sx={{ display: 'flex', gap: 1.5, justifyContent: 'center', flexWrap: 'wrap' }}>
                <Button
                  variant="contained"
                  component="label"
                  startIcon={<CloudUploadIcon />}
                  sx={{
                    px: 3, py: 1.1,
                    background: 'linear-gradient(135deg, #F97316 0%, #EA580C 100%)',
                    boxShadow: '0 0 20px rgba(249, 115, 22, 0.25)',
                    '&:hover': {
                      background: 'linear-gradient(135deg, #FB923C 0%, #F97316 100%)',
                      boxShadow: '0 0 30px rgba(249, 115, 22, 0.4)',
                    },
                  }}
                >
                  Upload File
                  <input type="file" hidden onChange={e => {
                    const next = e.currentTarget.files?.[0];
                    if (next) handleFileChange(next);
                    e.currentTarget.value = '';
                  }} accept="image/jpeg,image/png,image/webp" />
                </Button>
                <Tooltip title="Paste image from clipboard">
                  <Button
                    onClick={pasteImage}
                    variant="outlined"
                    startIcon={<ContentPasteIcon />}
                    sx={{ px: 3, py: 1.1, borderColor: 'rgba(59,130,246,0.3)', color: '#64748B' }}
                  >
                    Paste Image
                  </Button>
                </Tooltip>
              </Box>

              {file && !loading && (
                <Typography variant="caption" sx={{ display: 'block', mt: 2, color: '#475569' }}>
                  Selected: {file.name}
                </Typography>
              )}
            </Box>

            {/* Loading state */}
            {loading && (
              <Box
                sx={{
                  mt: 3, p: 3, borderRadius: '14px',
                  background: 'rgba(13, 21, 38, 0.7)',
                  border: '1px solid rgba(59, 130, 246, 0.12)',
                  display: 'flex', alignItems: 'center', gap: 2,
                }}
              >
                <CircularProgress size={24} sx={{ color: '#F97316', flexShrink: 0 }} />
                <Box>
                  <Typography variant="body2" sx={{ color: '#F1F5F9', fontWeight: 500 }}>Analyzing your chart…</Typography>
                </Box>
              </Box>
            )}

            {/* Error */}
            {error && (
              <Alert severity="error" sx={{ mt: 3, borderRadius: '12px' }}>
                {error}
              </Alert>
            )}
          </Box>

          {/* Results panel */}
          {prediction && previewUrl && (
            <Box sx={{ flex: '1 1 0', maxWidth: { lg: 560 }, width: '100%' }}>
              {/* Chart preview */}
              <Box
                sx={{
                  borderRadius: '16px', overflow: 'hidden',
                  border: '1px solid rgba(59, 130, 246, 0.15)',
                  mb: 3,
                  boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
                }}
              >
                <Box sx={{ position: 'relative', width: '100%', aspectRatio: '4/3' }}>
                  <Image
                    src={previewUrl}
                    alt="Uploaded stock chart"
                    fill
                    style={{ objectFit: 'contain', background: '#0D1526' }}
                    unoptimized
                  />
                </Box>
              </Box>

              {/* Prediction card */}
              <Box
                sx={{
                  p: 3, borderRadius: '18px',
                  background: 'rgba(13, 21, 38, 0.85)',
                  backdropFilter: 'blur(20px)',
                  border: `1px solid ${isLong ? 'rgba(16, 185, 129, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`,
                  boxShadow: isLong
                    ? '0 0 30px rgba(16, 185, 129, 0.1)'
                    : '0 0 30px rgba(239, 68, 68, 0.1)',
                }}
              >
                {/* Symbol + direction */}
                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 1, mb: 3 }}>
                  <Box>
                    <Typography variant="caption" sx={{ color: '#475569', textTransform: 'uppercase', letterSpacing: '0.07em', fontSize: '0.68rem' }}>
                      Detected Symbol
                    </Typography>
                    <Typography variant="h5" sx={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, color: '#F1F5F9', lineHeight: 1.1 }}>
                      {prediction.symbol ? displaySymbol(prediction.symbol) : 'N/A'}
                    </Typography>
                  </Box>
                  <Box
                    sx={{
                      display: 'flex', alignItems: 'center', gap: 1,
                      px: 2.5, py: 1.25, borderRadius: '12px',
                      background: isHold ? '#F59E0B18' : isLong ? 'rgba(16,185,129,0.18)' : 'rgba(239,68,68,0.18)',
                      border: `1px solid ${isLong ? 'rgba(52,211,153,0.35)' : 'rgba(248,113,113,0.35)'}`,
                    }}
                  >
                    {isHold ? <RemoveIcon sx={{color:'#FBBF24'}}/> : isLong
                      ? <TrendingUpIcon sx={{ fontSize: 22, color: '#10B981' }} />
                      : <TrendingDownIcon sx={{ fontSize: 22, color: '#EF4444' }} />
                    }
                    <Typography variant="h5" sx={{ fontWeight: 800, color: isHold ? '#FBBF24' : isLong ? '#10B981' : '#EF4444', fontSize: '1.3rem' }}>
                      {prediction.prediction}
                    </Typography>
                  </Box>
                </Box>

                {/* Price lines */}
                <Typography sx={{color:'#CBD5E1', mb:1}}>{chartSource[prediction.source]}</Typography>
                {prediction.rationale && (
                  <Typography variant="body2" sx={{color:'#CBD5E1', overflowWrap:'anywhere', mb:1}}>{prediction.rationale}</Typography>
                )}
                {notice && <Typography variant="body2" sx={{color:'#FBBF24', mb:2}}>{notice}</Typography>}
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
                  <PriceLine
                    label={prediction.source === 'vision' ? 'Chart close' : 'Market Price'}
                    value={formatMarketPrice(prediction.symbol ?? '', prediction.entry_price)}
                    accent={isLong ? '#10B981' : '#EF4444'}
                  />
                  <PriceLine
                    label="Target Price"
                    value={formatMarketPrice(prediction.symbol ?? '', prediction.exit_price)}
                    accent={isLong ? '#3B82F6' : '#F87171'}
                  />
                  {pnl && (
                    <PriceLine
                      label="Target Change"
                      value={`${Number(pnl) >= 0 ? '+' : ''}${pnl}%`}
                      accent={Number(pnl) >= 0 ? '#10B981' : '#EF4444'}
                    />
                  )}
                </Box>

                {/* Try another */}
                <Button
                  fullWidth
                  variant="outlined"
                  onClick={() => { setFile(null); setPrediction(null); setError(null); }}
                  sx={{ mt: 3, borderColor: 'rgba(59,130,246,0.2)', color: '#64748B', '&:hover': { borderColor: 'rgba(59,130,246,0.4)', color: '#94A3B8' } }}
                >
                  Analyze Another Chart
                </Button>
              </Box>

              {/* Disclaimer */}
              <Typography variant="caption" sx={{ display: 'block', mt: 2, color: '#334155', textAlign: 'center', fontSize: '0.7rem' }}>
                ⚠ AI analysis is for informational purposes only. Not financial advice.
              </Typography>
            </Box>
          )}
        </Box>
      </Box>
    </ThemeProvider>
  );
}
