'use client';

import { useState, DragEvent, ClipboardEvent, useEffect } from 'react';
import Image from 'next/image';
import { Box, Button, CircularProgress, Typography, Paper, Alert, Container, ThemeProvider } from '@mui/material';

import theme from '@/components/theme';

interface Prediction {
  prediction: string;
  entry_price: number | null;
  exit_price: number | null;
  symbol: string;
}

export default function PredictPage() {
  const [file, setFile] = useState<File | null>(null);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handlePredict = async (fileToPredict: File) => {
    setLoading(true);
    setError(null);
    setPrediction(null);

    const formData = new FormData();
    formData.append('file', fileToPredict);

    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/predict-from-image`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || 'Failed to get prediction');
      }

      const data = await res.json();
      setPrediction(data);
    } catch (error) {
      if (error instanceof Error) {
        setError(error.message);
      } else {
        setError('An unknown error occurred');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (file) {
      handlePredict(file);
    }
  }, [file]);

  const handleFileChange = (selectedFile: File) => {
    setFile(selectedFile);
  };

  const handleDragEnter = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileChange(e.dataTransfer.files[0]);
    }
  };

  const handlePaste = (e: ClipboardEvent<HTMLDivElement>) => {
    const items = e.clipboardData.items;
    for (let i = 0; i < items.length; i++) {
      if (items[i].type.indexOf('image') !== -1) {
        const blob = items[i].getAsFile();
        if (blob) {
          handleFileChange(blob as File);
        }
        break;
      }
    }
  };

  return (
    <ThemeProvider theme={theme}>
        <Container maxWidth="lg" sx={{textAlign: 'center', py: 8}}>
            <Typography variant="h4" component="h1" gutterBottom sx={{ mb: 6, fontWeight: 'bold', color: 'primary.main' }}>
                Market Insights AI - Chart Prediction
            </Typography>
            <Paper 
              elevation={8} 
              sx={{ 
                p: 3, 
                mb: 4,
                borderRadius: '16px',
                border: isDragging ? '3px dashed #90caf9' : '3px dashed #bdbdbd',
                transition: 'border .3s ease-in-out',
                textAlign: 'center',
                boxShadow: '0px 10px 30px rgba(0, 0, 0, 0.1)'
              }}
              onDragEnter={handleDragEnter}
              onDragOver={handleDragEnter}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onPaste={handlePaste}
              tabIndex={0}
            >
              <Typography variant="h5" component="h2" gutterBottom sx={{ mb: 1, color: 'text.primary' }}>
                Predict from Chart Image
              </Typography>
              <Typography variant="body2" color="text.secondary" gutterBottom sx={{ mb: 2 }}>
                Drag & drop your stock chart image here, paste it, or click to upload.
              </Typography>
              <Button variant="contained" component="label" 
                      sx={{ 
                        mt: 1, 
                        px: 4, 
                        py: 1.5, 
                        borderRadius: '10px', 
                        fontSize: '1rem',
                        fontWeight: 'bold',
                        background: 'linear-gradient(45deg, #FE6B8B 30%, #FF8E53 90%)',
                        boxShadow: '0 3px 5px 2px rgba(255, 105, 135, .3)',
                        '&:hover': {
                            background: 'linear-gradient(45deg, #FF8E53 30%, #FE6B8B 90%)',
                        }
                      }}>
                Upload File
                <input type="file" hidden onChange={(e) => e.target.files && handleFileChange(e.target.files[0])} accept="image/*" />
              </Button>
              {file && !prediction && !loading && <Typography sx={{ mt: 2, color: 'text.secondary' }}>Selected: {file.name}</Typography>}
            </Paper>

            {loading && <CircularProgress sx={{ mt: 3 }} />}
            {error && <Alert severity="error" sx={{ mt: 3 }}>{error}</Alert>}
            {prediction && file && (
                 <Box sx={{ mt: 6, display: 'flex', gap: 4, alignItems: 'flex-start' }}>
                    <Box sx={{ flex: 3, borderRadius: '16px', overflow: 'hidden', boxShadow: '0px 10px 30px rgba(0, 0, 0, 0.1)' }}>
                        <Image
                            src={URL.createObjectURL(file)}
                            alt="Stock chart"
                            width={800}
                            height={600}
                            layout="responsive"
                        />
                    </Box>
                    <Box sx={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 4 }}>
                        <Paper elevation={8} sx={{ p: 4, backgroundColor: 'background.paper', borderRadius: '16px', boxShadow: '0px 10px 30px rgba(0, 0, 0, 0.1)' }}>
                            <Typography variant="h5" gutterBottom sx={{ color: 'secondary.main', mb: 3, fontWeight: 'bold' }}>
                                Prediction
                            </Typography>
                            <Typography variant="h6" sx={{ mb: 2, color: 'text.primary' }}>Symbol: {prediction.symbol || 'N/A'}</Typography>
                            <Box sx={{
                                flex: 1,
                                background: prediction.prediction === 'Long' ? 'linear-gradient(to bottom, #66bb6a, #43a047)' : 'linear-gradient(to bottom, #ef5350, #d32f2f)',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                color: 'white',
                                padding: '15px',
                                borderRadius: '12px',
                                mb: 2,
                                boxShadow: '0 4px 8px rgba(0,0,0,0.2)'
                            }}>
                                <Typography variant="h4">{prediction.prediction === 'Long' ? 'Long' : 'Short'}</Typography>
                            </Box>
                            <Box sx={{
                                flex: 1,
                                background: prediction.prediction === 'Long' ? 'linear-gradient(to top, #ef5350, #d32f2f)' : 'linear-gradient(to top, #66bb6a, #43a047)',
                                display: 'flex',
                                flexDirection: 'column',
                                alignItems: 'center',
                                justifyContent: 'center',
                                color: 'white',
                                padding: '15px',
                                borderRadius: '12px',
                                boxShadow: '0 4px 8px rgba(0,0,0,0.2)'
                            }}>
                                <Typography variant="h5" sx={{ color: 'white' }}>Entry: {prediction.entry_price ? prediction.entry_price.toFixed(2) : 'N/A'}</Typography>
                                <Typography variant="h5" sx={{ color: 'white' }}>Exit: {prediction.exit_price ? prediction.exit_price.toFixed(2) : 'N/A'}</Typography>
                            </Box>
                        </Paper>
                    </Box>
                </Box>
            )}
        </Container>
    </ThemeProvider>
  );
}
