import { db, nextId, nowText, recalcStationCounts } from './mockData.js';
import crypto from 'node:crypto';

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function stationName(stationId) {
  return db.stations.find((station) => station.station_id === stationId)?.station_name || '';
}

function locationName(stationId) {
  return db.stations.find((station) => station.station_id === stationId)?.location || '';
}

function bikeCode(bikeId) {
  return db.bikes.find((bike) => bike.bike_id === bikeId)?.bike_code || '';
}

function userInfo(userId) {
  return db.users.find((user) => user.user_id === userId);
}

function hashPassword(password) {
  return crypto.createHash('sha256').update(String(password)).digest('hex').toUpperCase();
}

function validatePhone(phone) {
  if (!/^1[3-9]\d{9}$/.test(String(phone))) {
    throw new Error('手机号格式不正确');
  }
}

function validateText(value, message) {
  if (!String(value || '').trim()) {
    throw new Error(message);
  }
}

export function loginUser(phone, password) {
  const user = db.users.find(
    (item) => item.phone === phone && item.password_hash === hashPassword(password) && item.user_status === '正常'
  );
  if (!user) return null;
  const { password_hash: _passwordHash, ...safeUser } = user;
  return clone(safeUser);
}

export function getUser(userId) {
  const user = db.users.find((item) => item.user_id === Number(userId));
  if (!user) return null;
  const { password_hash: _passwordHash, ...safeUser } = user;
  return clone(safeUser);
}

export function loginAdmin(phone, password) {
  const admin = db.admins.find(
    (item) => item.phone === phone && item.password_hash === hashPassword(password) && item.admin_status === '正常'
  );
  if (!admin) return null;
  const { password_hash: _passwordHash, ...safeAdmin } = admin;
  return clone(safeAdmin);
}

export function registerUser({ username, phone, password }) {
  validateText(username, '用户名不能为空');
  validatePhone(phone);
  if (String(password || '').length < 6) {
    throw new Error('密码长度不能少于6位');
  }
  if (db.users.some((user) => user.phone === phone)) {
    throw new Error('手机号已被注册');
  }

  const user = {
    user_id: nextId(db.users, 'user_id'),
    username,
    phone,
    password_hash: hashPassword(password),
    balance: 0,
    register_time: nowText(),
    user_status: '正常'
  };
  db.users.push(user);

  const { password_hash: _passwordHash, ...safeUser } = user;
  return clone(safeUser);
}

export function dashboardStats() {
  return {
    user_count: db.users.length,
    bike_count: db.bikes.length,
    station_count: db.stations.length,
    ongoing_order_count: db.orders.filter((order) => order.order_status === '进行中').length,
    repair_bike_count: db.bikes.filter((bike) => bike.status === '维修中').length,
    total_income: db.payments
      .filter((payment) => payment.pay_status === '支付成功')
      .reduce((sum, payment) => sum + Number(payment.amount), 0)
  };
}

export function listStations() {
  recalcStationCounts();
  return clone(db.stations);
}

export function listBikes() {
  return clone(
    db.bikes.map((bike) => ({
      ...bike,
      station_name: stationName(bike.current_station_id)
    }))
  );
}

export function addBike({ bikeCode, stationId, purchaseDate, adminId, remark }) {
  validateText(bikeCode, '车辆编号不能为空');
  const targetStationId = Number(stationId);
  const station = db.stations.find((item) => item.station_id === targetStationId);
  if (!station || station.current_bike_count >= station.capacity) {
    throw new Error('指定停车点不存在或车位已满。');
  }
  if (db.bikes.some((bike) => bike.bike_code === bikeCode)) {
    throw new Error('车辆编号已存在，不能重复购入。');
  }
  if (adminId && !db.admins.some((admin) => admin.admin_id === Number(adminId) && admin.admin_status === '正常')) {
    throw new Error('管理员不存在或已被禁用。');
  }

  const bike = {
    bike_id: nextId(db.bikes, 'bike_id'),
    bike_code: bikeCode,
    status: '空闲',
    current_station_id: targetStationId,
    purchase_date: purchaseDate || nowText().slice(0, 10)
  };
  db.bikes.push(bike);
  db.bikeOperations.push({
    operation_id: nextId(db.bikeOperations, 'operation_id'),
    bike_id: bike.bike_id,
    admin_id: adminId ? Number(adminId) : null,
    operation_type: '购入',
    old_status: null,
    new_status: '空闲',
    old_station_id: null,
    new_station_id: targetStationId,
    operation_time: nowText(),
    remark: remark || null
  });
  recalcStationCounts();
  return clone({ ...bike, station_name: stationName(bike.current_station_id) });
}

export function updateBikeStatus({ bikeId, newStatus, stationId, adminId, remark }) {
  const bike = db.bikes.find((item) => item.bike_id === Number(bikeId));
  if (!bike) {
    throw new Error('单车不存在。');
  }
  if (adminId && !db.admins.some((admin) => admin.admin_id === Number(adminId) && admin.admin_status === '正常')) {
    throw new Error('管理员不存在或已被禁用。');
  }
  if (
    bike.status === '使用中' &&
    db.orders.some((order) => order.bike_id === Number(bikeId) && order.order_status === '进行中')
  ) {
    throw new Error('单车存在进行中订单，不能由管理员直接调整状态。');
  }
  const activeMaintenance = db.maintenance.some(
    (item) => item.bike_id === Number(bikeId) && ['待维修', '维修中'].includes(item.maintenance_status)
  );
  if (newStatus !== '维修中' && activeMaintenance) {
    throw new Error('单车存在未完成维修记录，必须先在维修模块完成处理。');
  }
  if (!['空闲', '维修中', '报废'].includes(newStatus)) {
    throw new Error('管理员只能将单车调整为空闲、维修中或报废。');
  }

  const oldStatus = bike.status;
  const oldStationId = bike.current_station_id;
  let newStationId = null;
  if (newStatus === '空闲') {
    newStationId = Number(stationId);
    const station = db.stations.find((item) => item.station_id === newStationId);
    const sameStation = oldStatus === '空闲' && oldStationId === newStationId;
    if (!station || (!sameStation && station.current_bike_count >= station.capacity)) {
      throw new Error('调整为空闲时必须选择存在且未满的停车点。');
    }
  }

  bike.status = newStatus;
  bike.current_station_id = newStationId;
  if (newStatus === '维修中' && !activeMaintenance) {
    db.maintenance.push({
      maintenance_id: nextId(db.maintenance, 'maintenance_id'),
      bike_id: bike.bike_id,
      admin_id: adminId ? Number(adminId) : null,
      feedback_id: null,
      repair_station_id: null,
      fault_desc: remark || '管理员手动标记维修',
      report_time: nowText(),
      repair_time: null,
      repair_result: null,
      maintenance_status: '待维修',
      cost: 0
    });
  }
  db.bikeOperations.push({
    operation_id: nextId(db.bikeOperations, 'operation_id'),
    bike_id: bike.bike_id,
    admin_id: adminId ? Number(adminId) : null,
    operation_type: '状态调整',
    old_status: oldStatus,
    new_status: newStatus,
    old_station_id: oldStationId,
    new_station_id: newStationId,
    operation_time: nowText(),
    remark: remark || null
  });
  recalcStationCounts();
  return clone({ ...bike, station_name: stationName(bike.current_station_id) });
}

export function listAvailableBikes(stationId) {
  return clone(
    db.bikes
      .filter((bike) => bike.status === '空闲' && bike.current_station_id === Number(stationId))
      .map((bike) => ({
        ...bike,
        station_name: stationName(bike.current_station_id)
      }))
  );
}

export function listOrders() {
  return clone(
    db.orders
      .map((order) => {
        const user = userInfo(order.user_id);
        return {
          order_id: order.order_id,
          username: user?.username || '',
          phone: user?.phone || '',
          bike_code: bikeCode(order.bike_id),
          start_station: stationName(order.start_station_id),
          target_station: stationName(order.target_station_id),
          end_station: stationName(order.end_station_id),
          cancel_reason: order.cancel_reason,
          start_time: order.start_time,
          end_time: order.end_time,
          duration_min: order.duration_min,
          cost: order.cost,
          order_status: order.order_status
        };
      })
      .sort((a, b) => b.order_id - a.order_id)
  );
}

export function listUserOrders(userId) {
  return clone(
    db.orders
      .filter((order) => order.user_id === Number(userId))
      .map((order) => ({
        ...order,
        bike_code: bikeCode(order.bike_id),
        start_station: stationName(order.start_station_id),
        target_station: stationName(order.target_station_id),
        end_station: stationName(order.end_station_id)
      }))
      .sort((a, b) => b.order_id - a.order_id)
  );
}

export function startRide(userId, bikeId, targetStationId) {
  const user = db.users.find((item) => item.user_id === Number(userId) && item.user_status === '正常');
  if (!user) throw new Error('用户不存在或已被禁用。');

  if (db.orders.some((order) => order.user_id === Number(userId) && order.order_status === '进行中')) {
    throw new Error('该用户已有进行中的订单，不能重复开锁。');
  }

  const bike = db.bikes.find((item) => item.bike_id === Number(bikeId));
  if (!bike || bike.status !== '空闲' || !bike.current_station_id) {
    throw new Error('单车不存在或当前不可使用。');
  }
  if (!db.stations.some((station) => station.station_id === Number(targetStationId))) {
    throw new Error('目的停车点不存在。');
  }

  const order = {
    order_id: nextId(db.orders, 'order_id'),
    user_id: Number(userId),
    bike_id: Number(bikeId),
    start_station_id: bike.current_station_id,
    target_station_id: Number(targetStationId),
    end_station_id: null,
    cancel_reason: null,
    start_time: nowText(),
    end_time: null,
    duration_min: null,
    cost: null,
    order_status: '进行中'
  };
  db.orders.push(order);
  bike.status = '使用中';
  bike.current_station_id = null;
  recalcStationCounts();
  return listUserOrders(userId);
}

export function cancelRide(orderId, cancelReason) {
  validateText(cancelReason, '取消订单必须填写原因');
  const order = db.orders.find((item) => item.order_id === Number(orderId));
  if (!order || order.order_status !== '进行中') {
    throw new Error('订单不存在或不是进行中状态。');
  }
  const station = db.stations.find((item) => item.station_id === order.start_station_id);
  if (!station || station.current_bike_count >= station.capacity) {
    throw new Error('起点停车点车位已满，不能取消并回滚车辆。');
  }
  const bike = db.bikes.find((item) => item.bike_id === order.bike_id);
  order.order_status = '已取消';
  order.end_time = nowText();
  order.cancel_reason = cancelReason;
  bike.status = '空闲';
  bike.current_station_id = order.start_station_id;
  recalcStationCounts();
  return clone(order);
}

export function finishRide(orderId, endStationId) {
  const order = db.orders.find((item) => item.order_id === Number(orderId));
  if (!order || order.order_status !== '进行中') {
    throw new Error('订单不存在或不是进行中状态。');
  }

  const station = db.stations.find((item) => item.station_id === Number(endStationId));
  if (Number(endStationId) !== Number(order.target_station_id)) {
    throw new Error('实际还车点必须与用户选择的目的停车点一致。');
  }
  if (!station || station.current_bike_count >= station.capacity) {
    throw new Error('终点停车点不存在或车位已满。');
  }

  const bike = db.bikes.find((item) => item.bike_id === order.bike_id);
  const duration = Math.max(1, Math.round((Date.now() - new Date(order.start_time).getTime()) / 60000));
  const rule = db.chargeRules
    .filter((item) => item.rule_status === '启用')
    .sort((a, b) => new Date(b.effective_time) - new Date(a.effective_time))[0];
  if (!rule) {
    throw new Error('当前没有启用的收费规则，无法完成结算。');
  }
  const billableMinutes = Math.max(0, duration - Number(rule.free_minutes || 0));
  let cost = Math.ceil(billableMinutes / Number(rule.unit_minutes)) * Number(rule.unit_price);
  if (rule.daily_cap != null && cost > Number(rule.daily_cap)) {
    cost = Number(rule.daily_cap);
  }
  order.end_station_id = Number(endStationId);
  order.end_time = nowText();
  order.duration_min = duration;
  order.cost = cost;
  order.order_status = '已完成';
  bike.status = '空闲';
  bike.current_station_id = Number(endStationId);
  recalcStationCounts();
  return clone({
    ...order,
    bike_code: bikeCode(order.bike_id),
    start_station: stationName(order.start_station_id),
    end_station: stationName(order.end_station_id)
  });
}

export function addPayment(orderId, payMethod, payStatus = '支付成功') {
  const order = db.orders.find((item) => item.order_id === Number(orderId));
  if (!order || order.order_status !== '已完成' || order.cost == null) {
    throw new Error('订单不存在或尚未完成，不能支付。');
  }

  if (!['支付成功', '支付失败'].includes(payStatus)) {
    throw new Error('新增支付记录只能为支付成功或支付失败。');
  }

  if (
    payStatus === '支付成功' &&
    db.payments.some((payment) => payment.order_id === Number(orderId) && ['支付成功', '已退款'].includes(payment.pay_status))
  ) {
    throw new Error('该订单已经支付，不能重复支付。');
  }

  const user = db.users.find((item) => item.user_id === order.user_id);
  if (payStatus === '支付成功' && payMethod === '余额' && user.balance < order.cost) {
    throw new Error('用户余额不足，无法完成余额支付。');
  }

  const payment = {
    payment_id: nextId(db.payments, 'payment_id'),
    order_id: Number(orderId),
    amount: order.cost,
    pay_time: nowText(),
    pay_method: payMethod,
    pay_status: payStatus,
    refund_time: null,
    refund_reason: null
  };
  db.payments.push(payment);
  if (payStatus === '支付成功' && payMethod === '余额') {
    user.balance = Number((user.balance - order.cost).toFixed(2));
    db.balanceLogs.push({
      log_id: nextId(db.balanceLogs, 'log_id'),
      user_id: user.user_id,
      change_type: '支付',
      related_id: payment.payment_id,
      amount: -order.cost,
      balance_after: user.balance,
      log_time: payment.pay_time
    });
  }
  return clone(payment);
}

export function refundPayment(paymentId, refundReason) {
  validateText(refundReason, '退款必须填写原因');
  const payment = db.payments.find((item) => item.payment_id === Number(paymentId));
  if (!payment || payment.pay_status !== '支付成功') {
    throw new Error('支付记录不存在或不是支付成功状态，不能退款。');
  }
  payment.pay_status = '已退款';
  payment.refund_time = nowText();
  payment.refund_reason = refundReason;

  if (payment.pay_method === '余额') {
    const order = db.orders.find((item) => item.order_id === payment.order_id);
    const user = db.users.find((item) => item.user_id === order.user_id);
    user.balance = Number((user.balance + payment.amount).toFixed(2));
    db.balanceLogs.push({
      log_id: nextId(db.balanceLogs, 'log_id'),
      user_id: user.user_id,
      change_type: '退款',
      related_id: payment.payment_id,
      amount: payment.amount,
      balance_after: user.balance,
      log_time: payment.refund_time
    });
  }
  return clone(payment);
}

export function addRecharge(userId, amount, payMethod) {
  const user = db.users.find((item) => item.user_id === Number(userId) && item.user_status === '正常');
  if (!user) throw new Error('用户不存在或已被禁用。');

  const recharge = {
    recharge_id: nextId(db.recharges, 'recharge_id'),
    user_id: Number(userId),
    amount: Number(amount),
    recharge_time: nowText(),
    pay_method: payMethod,
    recharge_status: '充值成功'
  };
  db.recharges.push(recharge);
  user.balance = Number((user.balance + Number(amount)).toFixed(2));
  db.balanceLogs.push({
    log_id: nextId(db.balanceLogs, 'log_id'),
    user_id: user.user_id,
    change_type: '充值',
    related_id: recharge.recharge_id,
    amount: Number(amount),
    balance_after: user.balance,
    log_time: recharge.recharge_time
  });
  return clone(recharge);
}

export function adminAddBalance({ adminId, userId, amount, reason }) {
  const admin = db.admins.find((item) => item.admin_id === Number(adminId) && item.admin_status === '正常');
  if (!admin) throw new Error('管理员不存在或已被禁用。');
  const user = db.users.find((item) => item.user_id === Number(userId) && item.user_status === '正常');
  if (!user) throw new Error('用户不存在或已被禁用。');
  if (Number(amount) <= 0) {
    throw new Error('管理员加款金额必须大于0。');
  }
  validateText(reason, '管理员加款必须填写原因。');

  user.balance = Number((Number(user.balance) + Number(amount)).toFixed(2));
  db.balanceLogs.push({
    log_id: nextId(db.balanceLogs, 'log_id'),
    user_id: user.user_id,
    change_type: '管理员加款',
    related_id: admin.admin_id,
    amount: Number(amount),
    balance_after: user.balance,
    log_time: nowText(),
    remark: reason
  });

  const { password_hash: _passwordHash, ...safeUser } = user;
  return clone(safeUser);
}

export function listPayments() {
  return clone(db.payments.slice().sort((a, b) => b.payment_id - a.payment_id));
}

export function listRecharges() {
  return clone(db.recharges.slice().sort((a, b) => b.recharge_id - a.recharge_id));
}

export function listBalanceLogs() {
  return clone(
    db.balanceLogs
      .map((log) => {
        const user = userInfo(log.user_id);
        return {
          ...log,
          username: user?.username || '',
          phone: user?.phone || ''
        };
      })
      .sort((a, b) => b.log_id - a.log_id)
  );
}

export function listChargeRules() {
  return clone(
    db.chargeRules
      .slice()
      .sort((a, b) => {
        if (a.rule_status !== b.rule_status) return a.rule_status === '启用' ? -1 : 1;
        return b.rule_id - a.rule_id;
      })
  );
}

export function listBikeOperations() {
  return clone(
    db.bikeOperations
      .map((item) => ({
        operation_id: item.operation_id,
        bike_code: bikeCode(item.bike_id),
        admin_name: db.admins.find((admin) => admin.admin_id === item.admin_id)?.admin_name || '',
        operation_type: item.operation_type,
        old_status: item.old_status,
        new_status: item.new_status,
        old_station: stationName(item.old_station_id),
        new_station: stationName(item.new_station_id),
        operation_time: item.operation_time,
        remark: item.remark
      }))
      .sort((a, b) => b.operation_id - a.operation_id)
  );
}

export function handleFeedback({ feedbackId, adminId, adminReply, feedbackStatus = '已处理' }) {
  const admin = db.admins.find((item) => item.admin_id === Number(adminId) && item.admin_status === '正常');
  if (!admin) throw new Error('管理员不存在或已被禁用。');
  if (!['待处理', '处理中', '已处理'].includes(feedbackStatus)) {
    throw new Error('反馈状态不合法。');
  }
  validateText(adminReply, '处理备注不能为空。');

  const item = db.feedback.find((feedback) => feedback.feedback_id === Number(feedbackId));
  if (!item) throw new Error('反馈记录不存在。');

  item.feedback_status = feedbackStatus;
  item.admin_reply = adminReply;
  return clone(item);
}

export function reportMaintenance(bikeId, adminId, faultDesc, feedbackId = null) {
  validateText(faultDesc, '故障描述不能为空');
  const bike = db.bikes.find((item) => item.bike_id === Number(bikeId));
  if (!bike || bike.status !== '空闲' || !bike.current_station_id) {
    throw new Error('单车不存在或当前不在可报修的空闲状态。');
  }
  if (db.maintenance.some((item) => item.bike_id === Number(bikeId) && ['待维修', '维修中'].includes(item.maintenance_status))) {
    throw new Error('该车辆已有未完成维修记录。');
  }

  const maintenance = {
    maintenance_id: nextId(db.maintenance, 'maintenance_id'),
    bike_id: Number(bikeId),
    admin_id: adminId ? Number(adminId) : null,
    feedback_id: feedbackId ? Number(feedbackId) : null,
    repair_station_id: null,
    fault_desc: faultDesc,
    report_time: nowText(),
    repair_time: null,
    repair_result: null,
    maintenance_status: '待维修',
    cost: 0
  };
  db.maintenance.push(maintenance);
  bike.status = '维修中';
  bike.current_station_id = null;
  recalcStationCounts();
  return clone(maintenance);
}

export function finishMaintenance(maintenanceId, repairResult, cost, newBikeStatus, repairStationId = null) {
  validateText(repairResult, '维修结果不能为空');
  const maintenance = db.maintenance.find((item) => item.maintenance_id === Number(maintenanceId));
  if (!maintenance || !['待维修', '维修中'].includes(maintenance.maintenance_status)) {
    throw new Error('维修记录不存在或已处理完成。');
  }
  if (!['空闲', '报废'].includes(newBikeStatus)) {
    throw new Error('维修完成后，单车状态只能为空闲或报废。');
  }
  if (newBikeStatus === '空闲') {
    const station = db.stations.find((item) => item.station_id === Number(repairStationId));
    if (!station || station.current_bike_count >= station.capacity) {
      throw new Error('维修完成为空闲时必须指定存在且未满的停车点。');
    }
  }

  maintenance.repair_time = nowText();
  maintenance.repair_result = repairResult;
  maintenance.maintenance_status = newBikeStatus === '报废' ? '无法维修' : '已完成';
  maintenance.cost = Number(cost);
  maintenance.repair_station_id = newBikeStatus === '空闲' ? Number(repairStationId) : null;

  const bike = db.bikes.find((item) => item.bike_id === maintenance.bike_id);
  bike.status = newBikeStatus;
  bike.current_station_id = newBikeStatus === '空闲' ? Number(repairStationId) : null;
  if (maintenance.feedback_id) {
    const feedback = db.feedback.find((item) => item.feedback_id === maintenance.feedback_id);
    if (feedback) {
      feedback.feedback_status = '已处理';
      feedback.admin_reply = repairResult;
    }
  }
  recalcStationCounts();
  return clone(maintenance);
}

export function listMaintenance() {
  return clone(
    db.maintenance
      .map((item) => ({
        ...item,
        bike_code: bikeCode(item.bike_id),
        admin_name: db.admins.find((admin) => admin.admin_id === item.admin_id)?.admin_name || ''
      }))
      .sort((a, b) => b.maintenance_id - a.maintenance_id)
  );
}

export function createFeedback({ userId, orderId, bikeId, feedbackType, content }) {
  validateText(content, '问题描述不能为空');
  if (feedbackType === '车辆故障' && !bikeId) {
    throw new Error('车辆故障反馈必须关联车辆。');
  }
  const feedback = {
    feedback_id: nextId(db.feedback, 'feedback_id'),
    user_id: Number(userId),
    order_id: orderId ? Number(orderId) : null,
    bike_id: bikeId ? Number(bikeId) : null,
    maintenance_id: null,
    feedback_type: feedbackType,
    content,
    feedback_time: nowText(),
    feedback_status: '待处理',
    admin_reply: ''
  };
  db.feedback.push(feedback);
  if (feedbackType === '车辆故障') {
    const maintenance = reportMaintenance(bikeId, null, content, feedback.feedback_id);
    feedback.maintenance_id = maintenance.maintenance_id;
    feedback.feedback_status = '处理中';
  }
  return clone(feedback);
}

export function listFeedback() {
  return clone(db.feedback.slice().sort((a, b) => b.feedback_id - a.feedback_id));
}

export function viewData(viewName) {
  const views = {
    bikeStatus: db.bikes.map((bike) => ({
      bike_id: bike.bike_id,
      bike_code: bike.bike_code,
      status: bike.status,
      station_name: stationName(bike.current_station_id),
      location: locationName(bike.current_station_id),
      purchase_date: bike.purchase_date
    })),
    userRideOrder: listOrders(),
    stationBikeCount: db.stations.map((station) => ({
      station_id: station.station_id,
      station_name: station.station_name,
      location: station.location,
      capacity: station.capacity,
      current_bike_count: station.current_bike_count,
      actual_bike_count: db.bikes.filter(
        (bike) => bike.status === '空闲' && bike.current_station_id === station.station_id
      ).length,
      available_slots: station.capacity - station.current_bike_count,
      count_check_result:
        station.current_bike_count ===
        db.bikes.filter((bike) => bike.status === '空闲' && bike.current_station_id === station.station_id).length
          ? '一致'
          : '不一致'
    })),
    userCostSummary: db.users.map((user) => {
      const orders = db.orders.filter(
        (order) => order.user_id === user.user_id && order.order_status === '已完成'
      );
      return {
        user_id: user.user_id,
        username: user.username,
        phone: user.phone,
        balance: user.balance,
        total_order_count: orders.length,
        total_cost: orders.reduce((sum, order) => sum + Number(order.cost || 0), 0),
        total_refund: db.payments
          .filter((payment) => payment.pay_status === '已退款' && orders.some((order) => order.order_id === payment.order_id))
          .reduce((sum, payment) => sum + Number(payment.amount || 0), 0)
      };
    }),
    balanceLog: listBalanceLogs(),
    chargeRule: listChargeRules(),
    bikeOperationLog: listBikeOperations(),
    feedbackMaintenance: db.feedback.map((feedback) => {
      const user = userInfo(feedback.user_id);
      const maintenance = db.maintenance.find((item) => item.maintenance_id === feedback.maintenance_id);
      return {
        feedback_id: feedback.feedback_id,
        username: user?.username || '',
        bike_code: bikeCode(feedback.bike_id),
        feedback_type: feedback.feedback_type,
        content: feedback.content,
        feedback_status: feedback.feedback_status,
        maintenance_id: feedback.maintenance_id,
        maintenance_status: maintenance?.maintenance_status || '',
        repair_result: maintenance?.repair_result || '',
        admin_reply: feedback.admin_reply,
        feedback_time: feedback.feedback_time
      };
    })
  };

  if (!views[viewName]) {
    throw new Error('未知视图');
  }
  return clone(views[viewName]);
}

export function listUsers() {
  return clone(db.users.map(({ password_hash: _passwordHash, ...user }) => user));
}
