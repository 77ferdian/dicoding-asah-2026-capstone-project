const express = require('express');
const authMiddleware = require('../../middlewares/authMiddleware');
const { createRateLimiter } = require('../../middlewares/rateLimiter');
const {
  postInsights,
  postChat,
  postChatFeedback,
  getChatHistory,
  getMlHealth,
  getAiMetrics,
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

const feedbackRateLimiter = createRateLimiter({
  windowMs: 60000,
  max: 30,
  message: 'Terlalu banyak pengiriman feedback. Coba lagi sebentar.',
});

router.get('/ml-health', getMlHealth);
router.get('/metrics', authMiddleware, getAiMetrics);
router.post('/insights', authMiddleware, aiRateLimiter, postInsights);
router.post('/chat', authMiddleware, aiRateLimiter, postChat);
router.post('/chat/feedback', authMiddleware, feedbackRateLimiter, postChatFeedback);
router.get('/chat/history', authMiddleware, getChatHistory);
router.post('/predict-aspect', authMiddleware, aiRateLimiter, predictAspect);
router.post('/predict-sentiment', authMiddleware, aiRateLimiter, predictSentiment);
router.post('/summarize', authMiddleware, aiRateLimiter, summarizeReviews);

module.exports = router;
