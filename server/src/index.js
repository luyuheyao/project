import cors from 'cors';
import dotenv from 'dotenv';
import express from 'express';
import { currentMode, run } from './repository.js';

dotenv.config();

const app = express();
const port = Number(process.env.PORT || 3001);

app.use(cors());
app.use(express.json());

function asyncRoute(handler) {
  return async (req, res) => {
    try {
      const data = await handler(req, res);
      if (!res.headersSent) {
        res.json({ success: true, data });
      }
    } catch (error) {
      res.status(400).json({
        success: false,
        message: error.originalError?.info?.message || error.message || '请求失败'
      });
    }
  };
}

app.get('/api/health', asyncRoute(async () => ({ mode: await currentMode() })));

app.post(
  '/api/auth/login',
  asyncRoute(async (req) => {
    const { role, phone, password } = req.body;
    const account =
      role === 'admin'
        ? await run('loginAdmin', phone, password)
        : await run('loginUser', phone, password);

    if (!account) {
      throw new Error('手机号或密码错误');
    }

    return { role, account };
  })
);

app.post(
  '/api/auth/register',
  asyncRoute(async (req) => run('registerUser', req.body))
);

app.get('/api/dashboard', asyncRoute(async () => run('dashboardStats')));
app.get('/api/stations', asyncRoute(async () => run('listStations')));
app.get('/api/bikes', asyncRoute(async () => run('listBikes')));
app.post(
  '/api/bikes',
  asyncRoute(async (req) =>
    run('addBike', {
      bikeCode: req.body.bikeCode,
      stationId: Number(req.body.stationId),
      purchaseDate: req.body.purchaseDate || null,
      adminId: req.body.adminId ? Number(req.body.adminId) : null,
      remark: req.body.remark || null
    })
  )
);
app.post(
  '/api/bikes/status',
  asyncRoute(async (req) =>
    run('updateBikeStatus', {
      bikeId: Number(req.body.bikeId),
      newStatus: req.body.newStatus,
      stationId: req.body.stationId ? Number(req.body.stationId) : null,
      adminId: req.body.adminId ? Number(req.body.adminId) : null,
      remark: req.body.remark || null
    })
  )
);
app.get('/api/users', asyncRoute(async () => run('listUsers')));
app.get(
  '/api/users/:userId',
  asyncRoute(async (req) => run('getUser', Number(req.params.userId)))
);
app.get(
  '/api/stations/:stationId/bikes',
  asyncRoute(async (req) => run('listAvailableBikes', Number(req.params.stationId)))
);
app.get('/api/orders', asyncRoute(async () => run('listOrders')));
app.get(
  '/api/users/:userId/orders',
  asyncRoute(async (req) => run('listUserOrders', Number(req.params.userId)))
);

app.post(
  '/api/rides/start',
  asyncRoute(async (req) =>
    run('startRide', Number(req.body.userId), Number(req.body.bikeId), Number(req.body.targetStationId))
  )
);

app.post(
  '/api/rides/finish',
  asyncRoute(async (req) => run('finishRide', Number(req.body.orderId), Number(req.body.endStationId)))
);
app.post(
  '/api/rides/cancel',
  asyncRoute(async (req) => run('cancelRide', Number(req.body.orderId), req.body.cancelReason))
);

app.post(
  '/api/payments',
  asyncRoute(async (req) => run('addPayment', Number(req.body.orderId), req.body.payMethod, req.body.payStatus))
);
app.get('/api/payments', asyncRoute(async () => run('listPayments')));
app.post(
  '/api/payments/refund',
  asyncRoute(async (req) => run('refundPayment', Number(req.body.paymentId), req.body.refundReason))
);

app.post(
  '/api/recharges',
  asyncRoute(async (req) => run('addRecharge', Number(req.body.userId), Number(req.body.amount), req.body.payMethod))
);
app.get('/api/recharges', asyncRoute(async () => run('listRecharges')));
app.get('/api/balance-logs', asyncRoute(async () => run('listBalanceLogs')));
app.get('/api/charge-rules', asyncRoute(async () => run('listChargeRules')));
app.get('/api/bike-operations', asyncRoute(async () => run('listBikeOperations')));
app.post(
  '/api/admin/users/balance',
  asyncRoute(async (req) =>
    run('adminAddBalance', {
      adminId: Number(req.body.adminId),
      userId: Number(req.body.userId),
      amount: Number(req.body.amount),
      reason: req.body.reason
    })
  )
);

app.post(
  '/api/maintenance/report',
  asyncRoute(async (req) => run('reportMaintenance', Number(req.body.bikeId), req.body.adminId, req.body.faultDesc))
);
app.post(
  '/api/maintenance/finish',
  asyncRoute(async (req) =>
    run(
      'finishMaintenance',
      Number(req.body.maintenanceId),
      req.body.repairResult,
      Number(req.body.cost),
      req.body.newBikeStatus,
      req.body.repairStationId ? Number(req.body.repairStationId) : null
    )
  )
);
app.get('/api/maintenance', asyncRoute(async () => run('listMaintenance')));

app.post(
  '/api/feedback',
  asyncRoute(async (req) => run('createFeedback', req.body))
);
app.get('/api/feedback', asyncRoute(async () => run('listFeedback')));

app.get(
  '/api/views/:viewName',
  asyncRoute(async (req) => run('viewData', req.params.viewName))
);

app.listen(port, () => {
  console.log(`[api] http://127.0.0.1:${port}`);
});

app.post(
  '/api/feedback/handle',
  asyncRoute(async (req) =>
    run('handleFeedback', {
      feedbackId: Number(req.body.feedbackId),
      adminId: Number(req.body.adminId),
      adminReply: req.body.adminReply,
      feedbackStatus: req.body.feedbackStatus || '已处理'
    })
  )
);