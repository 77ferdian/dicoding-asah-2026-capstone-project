const express = require('express');
const authMiddleware = require('../../middlewares/authMiddleware');
const { createRateLimiter } = require('../../middlewares/rateLimiter');
const {
  getMapData,
  listCandidates,
  addCandidate,
  deleteCandidate,
  analyzeCandidate,
  compareCandidates,
  generateInsight,
  geocodeAddress,
  scrapeReviews,
} = require('./ExpansionController');

const router = express.Router();

const insightRateLimiter = createRateLimiter({
  windowMs: 60000,
  max: 15,
  message: 'Terlalu banyak permintaan rekomendasi AI. Coba lagi beberapa saat.',
});

router.use(authMiddleware);

router.get('/map-data', getMapData);
router.get('/candidates', listCandidates);
router.post('/candidates', addCandidate);
router.delete('/candidates/:id', deleteCandidate);
router.post('/candidates/:id/analyze', analyzeCandidate);
router.post('/candidates/:id/insight', insightRateLimiter, generateInsight);
router.get('/compare', compareCandidates);
router.get('/geocode', geocodeAddress);
router.post('/scrape-reviews', scrapeReviews);

module.exports = router;
