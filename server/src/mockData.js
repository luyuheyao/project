export const db = {
  users: [
    {
      user_id: 1,
      username: '刘雨辰',
      phone: '13910001001',
      password_hash: '8D969EEF6ECAD3C29A3A629280E686CF0C3F5D5A86AFF3CA12020C923ADC6C92',
      balance: 48,
      register_time: '2026-06-20 09:00:00',
      user_status: '正常'
    },
    {
      user_id: 2,
      username: '陈思远',
      phone: '13910001002',
      password_hash: '8D969EEF6ECAD3C29A3A629280E686CF0C3F5D5A86AFF3CA12020C923ADC6C92',
      balance: 30,
      register_time: '2026-06-21 10:30:00',
      user_status: '正常'
    },
    {
      user_id: 3,
      username: '王梓涵',
      phone: '13910001003',
      password_hash: '8D969EEF6ECAD3C29A3A629280E686CF0C3F5D5A86AFF3CA12020C923ADC6C92',
      balance: 20,
      register_time: '2026-06-22 16:10:00',
      user_status: '正常'
    }
  ],
  admins: [
    {
      admin_id: 1,
      admin_name: '马建国',
      phone: '13920002001',
      password_hash: '240BE518FABD2724D0A5D3F7C534D983555785D93385154FC493F0A16C2F6BBC',
      role_name: '系统管理员',
      admin_status: '正常'
    },
    {
      admin_id: 2,
      admin_name: '顾明辉',
      phone: '13920002002',
      password_hash: '818289FDAABB21FEC2C2A055E5FC6922F5BFFAF842C23209CF8EFE5F9A74C44E',
      role_name: '维修管理员',
      admin_status: '正常'
    }
  ],
  stations: [
    {
      station_id: 1,
      station_name: '淮安大学北门停车点',
      location: '淮安大学北门附近',
      capacity: 20,
      current_bike_count: 2
    },
    {
      station_id: 2,
      station_name: '图书馆停车点',
      location: '淮安大学图书馆东侧',
      capacity: 15,
      current_bike_count: 3
    },
    {
      station_id: 3,
      station_name: '体育馆停车点',
      location: '淮安大学体育馆门口',
      capacity: 10,
      current_bike_count: 1
    },
    {
      station_id: 4,
      station_name: '食堂停车点',
      location: '学生食堂南侧',
      capacity: 12,
      current_bike_count: 1
    }
  ],
  bikes: [
    {
      bike_id: 1,
      bike_code: 'BIKE001',
      status: '空闲',
      current_station_id: 1,
      purchase_date: '2025-01-01'
    },
    {
      bike_id: 2,
      bike_code: 'BIKE002',
      status: '空闲',
      current_station_id: 1,
      purchase_date: '2025-01-01'
    },
    {
      bike_id: 3,
      bike_code: 'BIKE003',
      status: '空闲',
      current_station_id: 2,
      purchase_date: '2025-01-02'
    },
    {
      bike_id: 4,
      bike_code: 'BIKE004',
      status: '空闲',
      current_station_id: 2,
      purchase_date: '2025-01-02'
    },
    {
      bike_id: 5,
      bike_code: 'BIKE005',
      status: '维修中',
      current_station_id: null,
      purchase_date: '2025-01-03'
    },
    {
      bike_id: 6,
      bike_code: 'BIKE006',
      status: '空闲',
      current_station_id: 4,
      purchase_date: '2025-01-03'
    },
    {
      bike_id: 7,
      bike_code: 'BIKE007',
      status: '空闲',
      current_station_id: 2,
      purchase_date: '2025-02-10'
    }
  ],
  chargeRules: [
    {
      rule_id: 1,
      rule_name: '校园标准计费',
      unit_minutes: 30,
      unit_price: 1,
      free_minutes: 0,
      daily_cap: 20,
      effective_time: '2026-01-01 00:00:00',
      rule_status: '启用',
      description: '每30分钟1元，单日封顶20元'
    },
    {
      rule_id: 2,
      rule_name: '新用户优惠计费',
      unit_minutes: 30,
      unit_price: 0.8,
      free_minutes: 5,
      daily_cap: 15,
      effective_time: '2025-09-01 00:00:00',
      rule_status: '停用',
      description: '前5分钟免费，每30分钟0.8元'
    },
    {
      rule_id: 3,
      rule_name: '高峰期计费预案',
      unit_minutes: 20,
      unit_price: 1,
      free_minutes: 0,
      daily_cap: 25,
      effective_time: '2026-09-01 00:00:00',
      rule_status: '停用',
      description: '高峰期每20分钟1元，暂未启用'
    }
  ],
  bikeOperations: [
    {
      operation_id: 1,
      bike_id: 7,
      admin_id: 1,
      operation_type: '购入',
      old_status: null,
      new_status: '空闲',
      old_station_id: null,
      new_station_id: 2,
      operation_time: '2025-02-10 09:00:00',
      remark: '春季补充车辆'
    }
  ],
  orders: [
    {
      order_id: 1,
      user_id: 1,
      bike_id: 1,
      start_station_id: 1,
      target_station_id: 2,
      end_station_id: 2,
      cancel_reason: null,
      start_time: '2026-06-23 08:15:00',
      end_time: '2026-06-23 09:00:00',
      duration_min: 45,
      cost: 2,
      order_status: '已完成'
    }
  ],
  payments: [
    {
      payment_id: 1,
      order_id: 1,
      amount: 2,
      pay_time: '2026-06-23 09:02:00',
      pay_method: '余额',
      pay_status: '支付成功',
      refund_time: null,
      refund_reason: null
    }
  ],
  recharges: [
    {
      recharge_id: 1,
      user_id: 1,
      amount: 50,
      recharge_time: '2026-06-22 12:30:00',
      pay_method: '微信',
      recharge_status: '充值成功'
    },
    {
      recharge_id: 2,
      user_id: 2,
      amount: 30,
      recharge_time: '2026-06-22 14:20:00',
      pay_method: '支付宝',
      recharge_status: '充值成功'
    }
  ],
  balanceLogs: [
    {
      log_id: 1,
      user_id: 1,
      change_type: '充值',
      related_id: 1,
      amount: 50,
      balance_after: 50,
      log_time: '2026-06-22 12:30:00'
    },
    {
      log_id: 2,
      user_id: 1,
      change_type: '支付',
      related_id: 1,
      amount: -2,
      balance_after: 48,
      log_time: '2026-06-23 09:02:00'
    }
  ],
  maintenance: [
    {
      maintenance_id: 1,
      bike_id: 5,
      admin_id: 2,
      feedback_id: null,
      repair_station_id: null,
      fault_desc: '车链松动，需要维修',
      report_time: '2026-06-23 10:10:00',
      repair_time: null,
      repair_result: null,
      maintenance_status: '维修中',
      cost: 0
    }
  ],
  feedback: [
    {
      feedback_id: 1,
      user_id: 1,
      order_id: 1,
      bike_id: 1,
      maintenance_id: null,
      feedback_type: '扣费问题',
      content: '订单费用希望核实一下',
      feedback_time: '2026-06-23 09:10:00',
      feedback_status: '待处理',
      admin_reply: ''
    }
  ]
};

export function nextId(rows, field) {
  return Math.max(0, ...rows.map((row) => Number(row[field]) || 0)) + 1;
}

export function nowText() {
  return new Date().toISOString().slice(0, 19).replace('T', ' ');
}

export function recalcStationCounts() {
  for (const station of db.stations) {
    station.current_bike_count = db.bikes.filter(
      (bike) => bike.status === '空闲' && bike.current_station_id === station.station_id
    ).length;
  }
}
