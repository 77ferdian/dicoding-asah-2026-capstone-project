const express = require('express');
const authMiddleware = require('../../middlewares/authMiddleware');
const {
  postInsights,
  getMlHealth,
  predictAspect,
  predictSentiment,
  summarizeReviews,
} = require('./AiController');

const router = express.Router();

router.get('/ml-health', getMlHealth);
router.post('/insights', authMiddleware, postInsights);
router.post('/predict-aspect', authMiddleware, predictAspect);
router.post('/predict-sentiment', authMiddleware, predictSentiment);
router.post('/summarize', authMiddleware, summarizeReviews);

module.exports = router;
