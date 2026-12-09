const express = require('express');
const authMiddleware = require('../../middlewares/authMiddleware');
const { createRateLimiter } = require('../../middlewares/rateLimiter');
const {
  postInsights,
  postChat,
  getChatHistory,
  getMlHealth,
  predictAspect,
  predictSentiment,
  summarizeReviews,
} = require('./AiController');

const router = express.Router();

const aiRateLimiter = createRateLimiter({
  windowMs: 60000,
  max: 15,
  message: 'Terlalu banyak permintaan AI. Coba lagi dalam 1 menit.',
});

router.get('/ml-health', getMlHealth);
router.post('/insights', authMiddleware, aiRateLimiter, postInsights);
router.post('/chat', authMiddleware, aiRateLimiter, postChat);
router.get('/chat/history', authMiddleware, getChatHistory);
router.post('/predict-aspect', authMiddleware, predictAspect);
router.post('/predict-sentiment', authMiddleware, predictSentiment);
router.post('/summarize', authMiddleware, summarizeReviews);

module.exports = router;
