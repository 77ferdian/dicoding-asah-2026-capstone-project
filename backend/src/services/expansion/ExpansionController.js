const ExpansionService = require('./ExpansionService');
const InvariantError = require('../../exceptions/InvariantError');

const getMapData = async (req, res, next) => {
  try {
    const data = await ExpansionService.getMapData();
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const listCandidates = async (req, res, next) => {
  try {
    const data = await ExpansionService.listCandidates(req.userId);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const addCandidate = async (req, res, next) => {
  try {
    const { label, lat, lng, placeId } = req.body || {};
    if (typeof label !== 'string' || !label.trim()) {
      throw new InvariantError('label wajib diisi.');
    }
    if (label.trim().length > 150) {
      throw new InvariantError('label maksimal 150 karakter.');
    }

    const numLat = Number(lat);
    const numLng = Number(lng);
    if (!Number.isFinite(numLat) || numLat < -90 || numLat > 90) {
      throw new InvariantError('lat harus berupa angka valid antara -90 dan 90.');
    }
    if (!Number.isFinite(numLng) || numLng < -180 || numLng > 180) {
      throw new InvariantError('lng harus berupa angka valid antara -180 dan 180.');
    }

    const data = await ExpansionService.addCandidate({
      userId: req.userId,
      label: label.trim(),
      lat: numLat,
      lng: numLng,
      placeId: placeId || null,
    });
    return res.status(201).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const deleteCandidate = async (req, res, next) => {
  try {
    await ExpansionService.deleteCandidate(req.params.id, req.userId);
    return res.status(200).json({ status: 'success', message: 'Kandidat dihapus.' });
  } catch (err) {
    return next(err);
  }
};

const analyzeCandidate = async (req, res, next) => {
  try {
    const { radius, weights, supportingFactors } = req.body || {};
    if (radius !== undefined) {
      const numRadius = Number(radius);
      if (!Number.isFinite(numRadius) || numRadius < 100 || numRadius > 5000) {
        throw new InvariantError('radius harus berada di antara 100 hingga 5000 meter.');
      }
    }
    const data = await ExpansionService.analyzeCandidate(req.params.id, {
      userId: req.userId,
      radius: radius !== undefined ? Number(radius) : 1000,
      weights: weights || null,
      supportingFactors: Array.isArray(supportingFactors) ? supportingFactors : [],
    });
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const compareCandidates = async (req, res, next) => {
  try {
    const ids = (req.query.ids || '').split(',').filter(Boolean);
    if (ids.length > 5) {
      throw new InvariantError('Maksimal 5 kandidat yang dapat dibandingkan sekaligus.');
    }
    const radius = req.query.radius !== undefined ? Number(req.query.radius) : 1000;
    const data = await ExpansionService.compareCandidates(ids, {
      userId: req.userId,
      radius,
    });
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const generateInsight = async (req, res, next) => {
  try {
    const data = await ExpansionService.generateInsight(req.params.id, {
      ...(req.body || {}),
      userId: req.userId,
    });
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const geocodeAddress = async (req, res, next) => {
  try {
    const { q } = req.query;
    if (typeof q !== 'string' || !q.trim()) {
      throw new InvariantError('Query pencarian (q) wajib diisi.');
    }
    if (q.trim().length > 150) {
      throw new InvariantError('Query pencarian maksimal 150 karakter.');
    }
    const data = await ExpansionService.geocodeAddress(q.trim());
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const scrapeReviews = async (req, res, next) => {
  try {
    const { placeIds, maxReviews } = req.body || {};
    if (!Array.isArray(placeIds) || !placeIds.length) {
      throw new InvariantError('placeIds harus berupa array yang tidak kosong.');
    }
    const data = await ExpansionService.scrapePlaceReviews(placeIds, maxReviews);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

module.exports = {
  getMapData,
  listCandidates,
  addCandidate,
  deleteCandidate,
  analyzeCandidate,
  compareCandidates,
  generateInsight,
  geocodeAddress,
  scrapeReviews,
};
