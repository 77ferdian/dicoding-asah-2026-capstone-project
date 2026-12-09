require('dotenv').config();
const express = require('express');

const corsConfig = require('./middlewares/corsConfig');
const errorHandler = require('./middlewares/errorHandler');
const UsersRoutes = require('./services/users/UsersRoutes');
const AuthRoutes = require('./services/authentications/AuthRoutes');
const ReviewsRoutes = require('./services/reviews/ReviewsRoutes');
const CompetitorsRoutes = require('./services/competitors/CompetitorsRoutes');
const AiRoutes = require('./services/ai/AiRoutes');
const ExpansionRoutes = require('./services/expansion/ExpansionRoutes');

const app = express();
const PORT = process.env.PORT || 5000;

// Security hardening
app.disable('x-powered-by');
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'no-referrer');
  next();
});

app.use(corsConfig);
app.use(express.json({ limit: '100kb' }));

// Health check
app.get('/health', (req, res) => {
  res.status(200).json({ status: 'success', message: 'Lintang Bakso API is running' });
});

// Routes
app.use('/users', UsersRoutes);
app.use('/authentications', AuthRoutes);
app.use('/reviews', ReviewsRoutes);
app.use('/competitors', CompetitorsRoutes);
app.use('/ai', AiRoutes);
app.use('/expansion', ExpansionRoutes);

// Global error handler
app.use(errorHandler);

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`✅ Lintang Bakso API running on port ${PORT}`);
  });
}

module.exports = app;
