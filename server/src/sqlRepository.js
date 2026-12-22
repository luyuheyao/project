import { getPool, sql } from './database.js';
import crypto from 'node:crypto';

function rows(result) {
  return result.recordset || [];
}

function hashPassword(password) {
  return crypto.createHash('sha256').update(String(password)).digest('hex').toUpperCase();
}

export async function listTable(tableName) {
  const pool = await getPool();
  const result = await pool.request().query(`SELECT * FROM ${tableName}`);
  return rows(result);
}

export async function loginUser(phone, password) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('phone', sql.VarChar(20), phone)
    .input('password_hash', sql.VarChar(64), hashPassword(password))
    .query(
      `SELECT user_id, username, phone, balance, user_status
       FROM [User]
       WHERE phone = @phone AND password_hash = @password_hash AND user_status = N'正常'`
    );
  return rows(result)[0] || null;
}

export async function getUser(userId) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('user_id', sql.Int, userId)
    .query(
      `SELECT user_id, username, phone, balance, user_status
       FROM [User]
       WHERE user_id = @user_id`
    );
  return rows(result)[0] || null;
}

export async function listUsers() {
  const pool = await getPool();
  const result = await pool.request().query(
    `SELECT user_id, username, phone, balance, register_time, user_status
     FROM [User]
     ORDER BY user_id`
  );
  return rows(result);
}

export async function loginAdmin(phone, password) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('phone', sql.VarChar(20), phone)
    .input('password_hash', sql.VarChar(64), hashPassword(password))
    .query(
      `SELECT admin_id, admin_name, phone, role_name, admin_status
       FROM [Admin]
       WHERE phone = @phone AND password_hash = @password_hash AND admin_status = N'正常'`
    );
  return rows(result)[0] || null;
}

export async function registerUser({ username, phone, password }) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('username', sql.NVarChar(50), username)
    .input('phone', sql.VarChar(20), phone)
    .input('password_hash', sql.VarChar(64), hashPassword(password))
    .execute('usp_RegisterUser');
  return rows(result)[0];
}

export async function dashboardStats() {
  const pool = await getPool();
  const result = await pool.request().query(
    `SELECT
       (SELECT COUNT(*) FROM [User]) AS user_count,
       (SELECT COUNT(*) FROM Bike) AS bike_count,
       (SELECT COUNT(*) FROM Station) AS station_count,
       (SELECT COUNT(*) FROM Ride_Order WHERE order_status = N'进行中') AS ongoing_order_count,
       (SELECT COUNT(*) FROM Bike WHERE status = N'维修中') AS repair_bike_count,
       ISNULL((SELECT SUM(amount) FROM Payment WHERE pay_status = N'支付成功'), 0) AS total_income`
  );
  return rows(result)[0];
}

export async function listStations() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM Station ORDER BY station_id'));
}

export async function listBikes() {
  const pool = await getPool();
  return rows(
    await pool.request().query(
      `SELECT B.*, S.station_name
       FROM Bike B
       LEFT JOIN Station S ON B.current_station_id = S.station_id
       ORDER BY B.bike_id`
    )
  );
}

export async function addBike({ bikeCode, stationId, purchaseDate, adminId, remark }) {
  const pool = await getPool();
  await pool
    .request()
    .input('bike_code', sql.VarChar(30), bikeCode)
    .input('station_id', sql.Int, stationId)
    .input('purchase_date', sql.Date, purchaseDate || null)
    .input('admin_id', sql.Int, adminId || null)
    .input('remark', sql.NVarChar(200), remark || null)
    .execute('usp_AddBike');

  const result = await pool
    .request()
    .input('bike_code', sql.VarChar(30), bikeCode)
    .query(
      `SELECT B.*, S.station_name
       FROM Bike B
       LEFT JOIN Station S ON B.current_station_id = S.station_id
       WHERE B.bike_code = @bike_code`
    );
  return rows(result)[0];
}

export async function updateBikeStatus({ bikeId, newStatus, stationId, adminId, remark }) {
  const pool = await getPool();
  await pool
    .request()
    .input('bike_id', sql.Int, bikeId)
    .input('new_status', sql.NVarChar(20), newStatus)
    .input('station_id', sql.Int, stationId || null)
    .input('admin_id', sql.Int, adminId || null)
    .input('remark', sql.NVarChar(200), remark || null)
    .execute('usp_UpdateBikeStatus');

  const result = await pool
    .request()
    .input('bike_id', sql.Int, bikeId)
    .query(
      `SELECT B.*, S.station_name
       FROM Bike B
       LEFT JOIN Station S ON B.current_station_id = S.station_id
       WHERE B.bike_id = @bike_id`
    );
  return rows(result)[0];
}

export async function listAvailableBikes(stationId) {
  const pool = await getPool();
  return rows(
    await pool
      .request()
      .input('station_id', sql.Int, stationId)
      .query(
        `SELECT B.*, S.station_name
         FROM Bike B
         INNER JOIN Station S ON B.current_station_id = S.station_id
         WHERE B.current_station_id = @station_id AND B.status = N'空闲'
         ORDER BY B.bike_id`
      )
  );
}

export async function listOrders() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM V_UserRideOrder ORDER BY order_id DESC'));
}

export async function listUserOrders(userId) {
  const pool = await getPool();
  return rows(
    await pool
      .request()
      .input('user_id', sql.Int, userId)
      .query(
        `SELECT R.*, B.bike_code, SS.station_name AS start_station,
                TS.station_name AS target_station, ES.station_name AS end_station
         FROM Ride_Order R
         INNER JOIN Bike B ON R.bike_id = B.bike_id
         INNER JOIN Station SS ON R.start_station_id = SS.station_id
         LEFT JOIN Station TS ON R.target_station_id = TS.station_id
         LEFT JOIN Station ES ON R.end_station_id = ES.station_id
         WHERE R.user_id = @user_id
         ORDER BY R.order_id DESC`
      )
  );
}

export async function startRide(userId, bikeId, targetStationId) {
  const pool = await getPool();
  await pool
    .request()
    .input('user_id', sql.Int, userId)
    .input('bike_id', sql.Int, bikeId)
    .input('target_station_id', sql.Int, targetStationId || null)
    .execute('usp_StartRide');
  return listUserOrders(userId);
}

export async function cancelRide(orderId, cancelReason) {
  const pool = await getPool();
  await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .input('cancel_reason', sql.NVarChar(200), cancelReason)
    .execute('usp_CancelRide');
  const result = await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .query('SELECT * FROM Ride_Order WHERE order_id = @order_id');
  return rows(result)[0];
}

export async function finishRide(orderId, endStationId) {
  const pool = await getPool();
  await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .input('end_station_id', sql.Int, endStationId)
    .execute('usp_FinishRide');
  const result = await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .query('SELECT * FROM Ride_Order WHERE order_id = @order_id');
  return rows(result)[0];
}

export async function addPayment(orderId, payMethod, payStatus = '支付成功') {
  const pool = await getPool();
  await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .input('pay_method', sql.NVarChar(20), payMethod)
    .input('pay_status', sql.NVarChar(20), payStatus)
    .execute('usp_AddPayment');
  const result = await pool
    .request()
    .input('order_id', sql.Int, orderId)
    .query('SELECT * FROM Payment WHERE order_id = @order_id');
  return rows(result)[0];
}

export async function refundPayment(paymentId, refundReason) {
  const pool = await getPool();
  await pool
    .request()
    .input('payment_id', sql.Int, paymentId)
    .input('refund_reason', sql.NVarChar(200), refundReason)
    .execute('usp_RefundPayment');
  const result = await pool
    .request()
    .input('payment_id', sql.Int, paymentId)
    .query('SELECT * FROM Payment WHERE payment_id = @payment_id');
  return rows(result)[0];
}

export async function addRecharge(userId, amount, payMethod) {
  const pool = await getPool();
  await pool
    .request()
    .input('user_id', sql.Int, userId)
    .input('amount', sql.Decimal(10, 2), amount)
    .input('pay_method', sql.NVarChar(20), payMethod)
    .execute('usp_AddRecharge');
  const result = await pool
    .request()
    .input('user_id', sql.Int, userId)
    .query('SELECT TOP 1 * FROM Recharge WHERE user_id = @user_id ORDER BY recharge_id DESC');
  return rows(result)[0];
}

export async function adminAddBalance({ adminId, userId, amount, reason }) {
  const pool = await getPool();
  await pool
    .request()
    .input('admin_id', sql.Int, adminId)
    .input('user_id', sql.Int, userId)
    .input('amount', sql.Decimal(10, 2), amount)
    .input('reason', sql.NVarChar(200), reason)
    .execute('usp_AdminAddBalance');

  return getUser(userId);
}

export async function listPayments() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM Payment ORDER BY payment_id DESC'));
}

export async function listBalanceLogs() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM V_BalanceLog ORDER BY log_id DESC'));
}

export async function listRecharges() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM Recharge ORDER BY recharge_id DESC'));
}

export async function listChargeRules() {
  const pool = await getPool();
  return rows(
    await pool.request().query(
      `SELECT *
       FROM V_ChargeRule
       ORDER BY CASE WHEN rule_status = N'启用' THEN 0 ELSE 1 END, effective_time DESC, rule_id DESC`
    )
  );
}

export async function listBikeOperations() {
  const pool = await getPool();
  return rows(await pool.request().query('SELECT * FROM V_BikeOperationLog ORDER BY operation_id DESC'));
}

export async function handleFeedback({ feedbackId, adminId, adminReply, feedbackStatus = '已处理' }) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('feedback_id', sql.Int, feedbackId)
    .input('admin_id', sql.Int, adminId)
    .input('admin_reply', sql.NVarChar(300), adminReply)
    .input('feedback_status', sql.NVarChar(20), feedbackStatus)
    .execute('usp_HandleFeedback');
  return rows(result)[0];
}

export async function reportMaintenance(bikeId, adminId, faultDesc, feedbackId = null) {
  const pool = await getPool();
  await pool
    .request()
    .input('bike_id', sql.Int, bikeId)
    .input('admin_id', sql.Int, adminId || null)
    .input('fault_desc', sql.NVarChar(300), faultDesc)
    .input('feedback_id', sql.Int, feedbackId || null)
    .execute('usp_ReportMaintenance');
  const result = await pool.request().query('SELECT TOP 1 * FROM Maintenance ORDER BY maintenance_id DESC');
  return rows(result)[0];
}

export async function finishMaintenance(maintenanceId, repairResult, cost, newBikeStatus, repairStationId = null) {
  const pool = await getPool();
  await pool
    .request()
    .input('maintenance_id', sql.Int, maintenanceId)
    .input('repair_result', sql.NVarChar(300), repairResult)
    .input('cost', sql.Decimal(10, 2), cost)
    .input('new_bike_status', sql.NVarChar(20), newBikeStatus)
    .input('repair_station_id', sql.Int, repairStationId || null)
    .execute('usp_FinishMaintenance');
  const result = await pool
    .request()
    .input('maintenance_id', sql.Int, maintenanceId)
    .query('SELECT * FROM Maintenance WHERE maintenance_id = @maintenance_id');
  return rows(result)[0];
}

export async function listMaintenance() {
  const pool = await getPool();
  return rows(
    await pool.request().query(
      `SELECT M.*, B.bike_code, A.admin_name
       FROM Maintenance M
       INNER JOIN Bike B ON M.bike_id = B.bike_id
       LEFT JOIN [Admin] A ON M.admin_id = A.admin_id
       ORDER BY M.maintenance_id DESC`
    )
  );
}

export async function listFeedback() {
  const pool = await getPool();
  const result = await pool.request().query(
    `SELECT * FROM Feedback ORDER BY feedback_id DESC`
  );
  return rows(result);
}

export async function createFeedback({ userId, orderId, bikeId, feedbackType, content }) {
  const pool = await getPool();
  const result = await pool
    .request()
    .input('user_id', sql.Int, userId)
    .input('order_id', sql.Int, orderId || null)
    .input('bike_id', sql.Int, bikeId || null)
    .input('feedback_type', sql.NVarChar(30), feedbackType)
    .input('content', sql.NVarChar(300), content)
    .execute('usp_CreateFeedback');
  return rows(result)[0];
}

export async function viewData(viewName) {
  const allowList = {
    bikeStatus: 'V_BikeStatus',
    userRideOrder: 'V_UserRideOrder',
    stationBikeCount: 'V_StationBikeCount',
    userCostSummary: 'V_UserCostSummary',
    balanceLog: 'V_BalanceLog',
    chargeRule: 'V_ChargeRule',
    bikeOperationLog: 'V_BikeOperationLog',
    feedbackMaintenance: 'V_FeedbackMaintenance'
  };
  const table = allowList[viewName];
  if (!table) {
    throw new Error('未知视图');
  }
  const pool = await getPool();
  return rows(await pool.request().query(`SELECT * FROM ${table}`));
}
