<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">骑</div>
        <div>
          <h1>共享单车系统</h1>
          <p>{{ session ? roleText : '双端合一演示' }}</p>
        </div>
      </div>

      <template v-if="session">
        <div class="profile">
          <span>{{ accountName }}</span>
          <strong>{{ session.account.phone }}</strong>
        </div>
        <button
          v-for="item in currentMenus"
          :key="item.key"
          class="nav-item"
          :class="{ active: activePage === item.key }"
          type="button"
          @click="activePage = item.key"
        >
          <component :is="item.icon" :size="18" />
          <span>{{ item.label }}</span>
        </button>
        <button class="nav-item logout" type="button" @click="logout">
          <LogOut :size="18" />
          <span>退出登录</span>
        </button>
      </template>
    </aside>

    <main class="main-panel">
      <section v-if="!session" class="login-page">
        <div class="login-card">
          <div class="login-title">
            <h2>账号登录</h2>
            <p>用户端负责骑行支付，管理员端负责数据管理和视图统计</p>
          </div>

          <el-segmented
            v-model="loginForm.role"
            :options="[
              { label: '用户', value: 'user' },
              { label: '管理员', value: 'admin' }
            ]"
            block
          />

          <el-form label-position="top">
            <el-form-item label="手机号">
              <el-input v-model="loginForm.phone" placeholder="请输入手机号" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="loginForm.password" type="password" placeholder="请输入密码" show-password />
            </el-form-item>
            <el-button type="primary" size="large" :loading="loading" @click="login">
              登录系统
            </el-button>
          </el-form>

          <div class="quick-fill">
            <button type="button" @click="fillDemo('user')">填入用户测试账号</button>
            <button type="button" @click="fillDemo('admin')">填入管理员测试账号</button>
          </div>

          <div v-if="loginForm.role === 'user'" class="register-box">
            <h3>新用户注册</h3>
            <div class="register-grid">
              <el-input v-model="registerForm.username" placeholder="用户名" />
              <el-input v-model="registerForm.phone" placeholder="手机号" />
              <el-input v-model="registerForm.password" placeholder="密码" type="password" show-password />
              <el-button @click="register">创建用户</el-button>
            </div>
          </div>
        </div>
      </section>

      <template v-else>
        <header class="page-header">
          <div>
            <p>{{ roleText }}</p>
            <h2>{{ activeMenu?.label }}</h2>
          </div>
          <el-tag :type="apiMode === 'sql' ? 'success' : 'warning'" effect="plain">
            {{ apiMode === 'sql' ? 'SQL Server 已连接' : '演示数据模式' }}
          </el-tag>
        </header>

        <section v-if="activePage === 'ride'" class="page-section">
          <div class="section-grid two">
            <div class="panel">
              <div class="panel-title">
                <h3>选择路线</h3>
                <p>先选出发点和目的地，再选择可用单车开锁</p>
              </div>
              <el-form label-position="top">
                <el-form-item label="出发停车点">
                  <el-select v-model="rideForm.startStationId" placeholder="请选择出发点" filterable @change="loadAvailableBikes">
                    <el-option
                      v-for="station in stations"
                      :key="station.station_id"
                      :label="station.station_name"
                      :value="station.station_id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="目的停车点">
                  <el-select v-model="rideForm.targetStationId" placeholder="请选择目的地" filterable>
                    <el-option
                      v-for="station in stations"
                      :key="station.station_id"
                      :label="station.station_name"
                      :value="station.station_id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="可用单车">
                  <el-select v-model="rideForm.bikeId" placeholder="请选择单车">
                    <el-option
                      v-for="bike in availableBikes"
                      :key="bike.bike_id"
                      :label="`${bike.bike_code} · ${bike.station_name}`"
                      :value="bike.bike_id"
                    />
                  </el-select>
                </el-form-item>
                <el-button type="primary" :loading="loading" @click="startRide">
                  <Unlock :size="16" />
                  开始骑行
                </el-button>
              </el-form>
            </div>

            <div class="panel">
              <div class="panel-title">
                <h3>当前订单</h3>
                <p>结束骑行后系统自动计算时长和费用</p>
              </div>
              <div v-if="ongoingOrder" class="current-order">
                <strong>{{ ongoingOrder.bike_code }}</strong>
                <span>起点：{{ ongoingOrder.start_station }}</span>
                <span>目的地：{{ ongoingOrder.target_station || '未选择' }}</span>
                <el-select v-model="finishStationId" placeholder="选择实际还车点">
                  <el-option
                    v-for="station in stations"
                    :key="station.station_id"
                    :label="`${station.station_name} · 剩余 ${station.capacity - station.current_bike_count} 位`"
                    :value="station.station_id"
                  />
                </el-select>
                <div class="inline-actions">
                  <el-button type="success" @click="finishRide">结束骑行</el-button>
                  <el-button @click="cancelRide">取消订单</el-button>
                </div>
              </div>
              <el-empty v-else description="暂无进行中订单" />
            </div>
          </div>

          <StationList :stations="stations" />
        </section>

        <section v-else-if="activePage === 'userOrders'" class="page-section">
          <div class="panel">
            <div class="panel-title row">
              <div>
                <h3>我的订单与支付</h3>
                <p>完成订单后可选择余额、微信或支付宝支付</p>
              </div>
              <el-tag>余额：{{ currency(userBalance) }}</el-tag>
            </div>
            <el-table :data="userOrders" stripe>
              <el-table-column prop="order_id" label="订单号" width="90" />
              <el-table-column prop="bike_code" label="单车" width="110" />
              <el-table-column prop="start_station" label="起点" min-width="150" />
              <el-table-column prop="end_station" label="终点" min-width="150" />
              <el-table-column prop="duration_min" label="时长/分钟" width="110" />
              <el-table-column label="费用" width="100">
                <template #default="{ row }">{{ row.cost == null ? '-' : currency(row.cost) }}</template>
              </el-table-column>
              <el-table-column prop="order_status" label="状态" width="100" />
              <el-table-column label="支付" width="230">
                <template #default="{ row }">
                  <div v-if="row.order_status === '已完成' && !isPaid(row.order_id)" class="inline-actions">
                    <el-select v-model="paymentMethods[row.order_id]" size="small">
                      <el-option label="余额" value="余额" />
                      <el-option label="微信" value="微信" />
                      <el-option label="支付宝" value="支付宝" />
                    </el-select>
                    <el-button size="small" type="primary" @click="payOrder(row)">支付</el-button>
                  </div>
                  <el-tag v-else-if="isPaid(row.order_id)" type="success">已支付</el-tag>
                  <span v-else>-</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </section>

        <section v-else-if="activePage === 'wallet'" class="page-section">
          <div class="section-grid two">
            <div class="panel wallet-panel">
              <div class="balance-card">
                <span>当前余额</span>
                <strong>{{ currency(userBalance) }}</strong>
              </div>
              <el-form label-position="top">
                <el-form-item label="充值金额">
                  <el-input-number v-model="rechargeForm.amount" :min="1" :step="5" />
                </el-form-item>
                <el-form-item label="支付方式">
                  <el-radio-group v-model="rechargeForm.payMethod">
                    <el-radio-button label="微信" />
                    <el-radio-button label="支付宝" />
                    <el-radio-button label="银行卡" />
                  </el-radio-group>
                </el-form-item>
                <el-button type="primary" @click="recharge">确认充值</el-button>
              </el-form>
            </div>
            <div class="panel">
              <div class="panel-title">
                <h3>充值记录</h3>
                <p>充值成功后余额由数据库触发器自动增加</p>
              </div>
              <el-table :data="recharges" stripe>
                <el-table-column prop="recharge_id" label="编号" width="80" />
                <el-table-column prop="amount" label="金额" width="100" />
                <el-table-column prop="pay_method" label="方式" width="100" />
                <el-table-column prop="recharge_status" label="状态" width="120" />
                <el-table-column prop="recharge_time" label="时间" min-width="180" />
              </el-table>
            </div>
          </div>
        </section>

        <section v-else-if="activePage === 'feedback'" class="page-section">
          <div class="section-grid two">
            <div class="panel">
              <div class="panel-title">
                <h3>问题反馈</h3>
                <p>普通问题进入反馈表，车辆故障可同步进入维修流程</p>
              </div>
              <el-form label-position="top">
                <el-form-item label="反馈类型">
                  <el-select v-model="feedbackForm.feedbackType">
                    <el-option label="车辆故障" value="车辆故障" />
                    <el-option label="扣费问题" value="扣费问题" />
                    <el-option label="停车点问题" value="停车点问题" />
                    <el-option label="其他问题" value="其他问题" />
                  </el-select>
                </el-form-item>
                <el-form-item label="关联订单">
                  <el-select v-model="feedbackForm.orderId" clearable placeholder="可选">
                    <el-option
                      v-for="order in userOrders"
                      :key="order.order_id"
                      :label="`订单 ${order.order_id} · ${order.bike_code}`"
                      :value="order.order_id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="关联车辆">
                  <el-select v-model="feedbackForm.bikeId" clearable placeholder="可选">
                    <el-option
                      v-for="bike in bikes"
                      :key="bike.bike_id"
                      :label="bike.bike_code"
                      :value="bike.bike_id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="问题描述">
                  <el-input v-model="feedbackForm.content" type="textarea" :rows="5" maxlength="300" show-word-limit />
                </el-form-item>
                <el-button type="primary" @click="submitFeedback">提交反馈</el-button>
              </el-form>
            </div>
            <div class="panel">
              <div class="panel-title">
                <h3>我的反馈</h3>
                <p>管理员可在后台查看并处理</p>
              </div>
              <el-table :data="myFeedback" stripe>
                <el-table-column prop="feedback_type" label="类型" width="110" />
                <el-table-column prop="content" label="内容" min-width="180" />
                <el-table-column label="状态" width="110">
                  <template #default="{ row }">
                    <el-tag :type="feedbackStatusType(row.display_status)" effect="plain">
                      {{ row.display_status }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="local_remark" label="处理备注" min-width="170" />
              </el-table>
            </div>
          </div>
        </section>

        <section v-else-if="activePage === 'dashboard'" class="page-section">
          <div class="metrics">
            <div v-for="metric in metrics" :key="metric.label" class="metric-card">
              <span>{{ metric.label }}</span>
              <strong>{{ metric.value }}</strong>
            </div>
          </div>
          <div class="section-grid two">
            <StationList :stations="stations" />
            <div class="panel">
              <div class="panel-title">
                <h3>最近订单</h3>
                <p>来自 V_UserRideOrder 或演示数据</p>
              </div>
              <el-table :data="orders.slice(0, 6)" stripe>
                <el-table-column prop="order_id" label="订单" width="80" />
                <el-table-column prop="username" label="用户" width="100" />
                <el-table-column prop="bike_code" label="车辆" width="110" />
                <el-table-column prop="order_status" label="状态" width="100" />
                <el-table-column prop="cost" label="费用" width="90" />
              </el-table>
            </div>
          </div>
        </section>

        <section v-else-if="activePage === 'assets'" class="page-section">
          <div class="section-grid two">
            <StationList :stations="stations" />
            <div class="panel">
              <div class="panel-title">
                <h3>购入新车</h3>
                <p>新购车辆必须选择未满的停车点，入库后默认为空闲状态</p>
              </div>
              <el-form label-position="top" class="asset-form">
                <el-form-item label="车辆编号">
                  <el-input v-model="addBikeForm.bikeCode" placeholder="例如 BIKE037" />
                </el-form-item>
                <el-form-item label="投放停车点">
                  <el-select v-model="addBikeForm.stationId" placeholder="请选择停车点" filterable>
                    <el-option
                      v-for="station in stations"
                      :key="station.station_id"
                      :disabled="station.current_bike_count >= station.capacity"
                      :label="`${station.station_name} · 剩余 ${station.capacity - station.current_bike_count} 位`"
                      :value="station.station_id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="购入日期">
                  <el-date-picker
                    v-model="addBikeForm.purchaseDate"
                    value-format="YYYY-MM-DD"
                    type="date"
                    placeholder="默认今天"
                  />
                </el-form-item>
                <el-form-item label="备注">
                  <el-input v-model="addBikeForm.remark" placeholder="例如 新批次车辆入库" />
                </el-form-item>
                <el-button type="primary" @click="addBike">
                  <Plus :size="16" />
                  新增车辆
                </el-button>
              </el-form>
            </div>
          </div>

          <div class="panel">
            <div class="panel-title row">
              <div>
                <h3>车辆管理</h3>
                <p>管理员通过选项调整状态，数据库会校验停车点和维修约束</p>
              </div>
              <el-segmented v-model="bikeFilter" :options="['全部', '空闲', '使用中', '维修中', '报废']" />
            </div>
            <el-table :data="filteredBikes" stripe>
              <el-table-column prop="bike_code" label="车辆编号" width="120" />
              <el-table-column prop="status" label="当前状态" width="110" />
              <el-table-column prop="station_name" label="所在停车点" min-width="150" />
              <el-table-column prop="purchase_date" label="购入日期" width="130" />
              <el-table-column label="状态调整" min-width="430">
                <template #default="{ row }">
                  <div class="status-editor">
                    <el-select
                      v-model="bikeDraft(row).newStatus"
                      size="small"
                      :disabled="hasOngoingBikeOrder(row)"
                    >
                      <el-option label="空闲" value="空闲" />
                      <el-option label="维修中" value="维修中" />
                      <el-option label="报废" value="报废" />
                    </el-select>
                    <el-select
                      v-if="bikeDraft(row).newStatus === '空闲'"
                      v-model="bikeDraft(row).stationId"
                      size="small"
                      placeholder="停车点"
                      filterable
                      :disabled="hasOngoingBikeOrder(row)"
                    >
                      <el-option
                        v-for="station in stations"
                        :key="station.station_id"
                        :disabled="isStationFullForBike(station, row)"
                        :label="`${station.station_name} · 剩余 ${station.capacity - station.current_bike_count} 位`"
                        :value="station.station_id"
                      />
                    </el-select>
                    <el-input
                      v-model="bikeDraft(row).remark"
                      size="small"
                      placeholder="调整原因"
                      :disabled="hasOngoingBikeOrder(row)"
                    />
                    <el-button
                      size="small"
                      type="primary"
                      :disabled="hasOngoingBikeOrder(row)"
                      @click="saveBikeStatus(row)"
                    >
                      <Save :size="14" />
                      保存
                    </el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <div class="panel">
            <div class="panel-title">
              <h3>车辆操作日志</h3>
              <p>记录车辆购入和状态调整，便于追溯管理员操作</p>
            </div>
            <el-table :data="bikeOperations.slice(0, 8)" stripe>
              <el-table-column prop="operation_id" label="编号" width="80" />
              <el-table-column prop="bike_code" label="车辆" width="110" />
              <el-table-column prop="admin_name" label="管理员" width="110" />
              <el-table-column prop="operation_type" label="类型" width="110" />
              <el-table-column prop="old_status" label="原状态" width="100" />
              <el-table-column prop="new_status" label="新状态" width="100" />
              <el-table-column prop="new_station" label="新停车点" min-width="150" />
              <el-table-column prop="remark" label="备注" min-width="160" />
              <el-table-column prop="operation_time" label="时间" min-width="180" />
            </el-table>
          </div>
        </section>

        <section v-else-if="activePage === 'adminOrders'" class="page-section">
          <div class="panel">
            <div class="panel-title">
              <h3>订单、支付与充值</h3>
              <p>集中查看用户骑行和资金流水</p>
            </div>
            <el-tabs>
              <el-tab-pane label="骑行订单">
                <el-table :data="orders" stripe>
                  <el-table-column prop="order_id" label="订单" width="80" />
                  <el-table-column prop="username" label="用户" width="100" />
                  <el-table-column prop="bike_code" label="车辆" width="110" />
                  <el-table-column prop="start_station" label="起点" min-width="150" />
                  <el-table-column prop="end_station" label="终点" min-width="150" />
                  <el-table-column prop="cost" label="费用" width="90" />
                  <el-table-column prop="order_status" label="状态" width="100" />
                </el-table>
              </el-tab-pane>
              <el-tab-pane label="支付记录">
                <el-table :data="payments" stripe>
                  <el-table-column prop="payment_id" label="编号" width="80" />
                  <el-table-column prop="order_id" label="订单" width="90" />
                  <el-table-column prop="amount" label="金额" width="100" />
                  <el-table-column prop="pay_method" label="方式" width="100" />
                  <el-table-column prop="pay_status" label="状态" width="110" />
                  <el-table-column prop="refund_reason" label="退款原因" min-width="150" />
                  <el-table-column prop="pay_time" label="时间" min-width="180" />
                  <el-table-column label="操作" width="110">
                    <template #default="{ row }">
                      <el-button
                        v-if="row.pay_status === '支付成功'"
                        size="small"
                        @click="refundPayment(row)"
                      >
                        退款
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </el-tab-pane>
              <el-tab-pane label="充值记录">
                <el-table :data="recharges" stripe>
                  <el-table-column prop="recharge_id" label="编号" width="80" />
                  <el-table-column prop="user_id" label="用户ID" width="90" />
                  <el-table-column prop="amount" label="金额" width="100" />
                  <el-table-column prop="pay_method" label="方式" width="100" />
                  <el-table-column prop="recharge_status" label="状态" width="120" />
                  <el-table-column prop="recharge_time" label="时间" min-width="180" />
                </el-table>
              </el-tab-pane>
              <el-tab-pane label="用户余额管理">
                <div class="admin-money-layout">
                  <el-form label-position="top" class="admin-money-form">
                    <el-form-item label="选择用户">
                      <el-select v-model="adminBalanceForm.userId" placeholder="请选择用户" filterable>
                        <el-option
                          v-for="user in users"
                          :key="user.user_id"
                          :label="`${user.username} · ${user.phone} · ${currency(user.balance)}`"
                          :value="user.user_id"
                        />
                      </el-select>
                    </el-form-item>
                    <el-form-item label="加款金额">
                      <el-input-number v-model="adminBalanceForm.amount" :min="1" :step="5" />
                    </el-form-item>
                    <el-form-item label="加款原因">
                      <el-input v-model="adminBalanceForm.reason" placeholder="例如 活动补贴、异常补偿" />
                    </el-form-item>
                    <el-button type="primary" @click="adminAddBalance">
                      <WalletCards :size="16" />
                      给用户加钱
                    </el-button>
                  </el-form>
                  <el-table :data="users" stripe>
                    <el-table-column prop="user_id" label="用户ID" width="90" />
                    <el-table-column prop="username" label="姓名" width="110" />
                    <el-table-column prop="phone" label="手机号" width="130" />
                    <el-table-column label="余额" width="110">
                      <template #default="{ row }">{{ currency(row.balance) }}</template>
                    </el-table-column>
                    <el-table-column prop="user_status" label="状态" width="100" />
                    <el-table-column prop="register_time" label="注册时间" min-width="170" />
                  </el-table>
                </div>
              </el-tab-pane>
              <el-tab-pane label="余额流水">
                <el-table :data="balanceLogs" stripe>
                  <el-table-column prop="log_id" label="编号" width="80" />
                  <el-table-column prop="username" label="用户" width="100" />
                  <el-table-column prop="change_type" label="类型" width="100" />
                  <el-table-column prop="amount" label="变动金额" width="110" />
                  <el-table-column prop="balance_after" label="变动后余额" width="130" />
                  <el-table-column prop="remark" label="备注" min-width="160" />
                  <el-table-column prop="log_time" label="时间" min-width="180" />
                </el-table>
              </el-tab-pane>
              <el-tab-pane label="收费规则">
                <el-table :data="chargeRules" stripe>
                  <el-table-column prop="rule_id" label="编号" width="80" />
                  <el-table-column prop="rule_name" label="规则名称" min-width="150" />
                  <el-table-column prop="unit_minutes" label="计费分钟" width="100" />
                  <el-table-column label="单价" width="100">
                    <template #default="{ row }">{{ currency(row.unit_price) }}</template>
                  </el-table-column>
                  <el-table-column prop="free_minutes" label="免费分钟" width="100" />
                  <el-table-column label="封顶金额" width="110">
                    <template #default="{ row }">{{ row.daily_cap == null ? '-' : currency(row.daily_cap) }}</template>
                  </el-table-column>
                  <el-table-column prop="rule_status" label="状态" width="90" />
                  <el-table-column prop="description" label="说明" min-width="190" />
                  <el-table-column prop="effective_time" label="生效时间" min-width="180" />
                </el-table>
              </el-tab-pane>
            </el-tabs>
          </div>
        </section>

        <section v-else-if="activePage === 'maintenance'" class="page-section">
          <div class="section-grid two">
            <div class="panel">
              <div class="panel-title">
                <h3>维修处理</h3>
                <p>报修和完修会联动车辆状态</p>
              </div>
              <el-table :data="maintenance" stripe>
                <el-table-column prop="maintenance_id" label="编号" width="80" />
                <el-table-column prop="bike_code" label="车辆" width="110" />
                <el-table-column prop="fault_desc" label="故障描述" min-width="180" />
                <el-table-column prop="maintenance_status" label="状态" width="110" />
                <el-table-column label="操作" width="150">
                  <template #default="{ row }">
                    <el-button
                      v-if="['待维修', '维修中'].includes(row.maintenance_status)"
                      size="small"
                      type="primary"
                      @click="completeMaintenance(row)"
                    >
                      完成维修
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
            <div class="panel">
              <div class="panel-title">
                <h3>用户反馈</h3>
                <p>来自用户端的问题反馈页面</p>
              </div>
              <el-table :data="managedFeedback" stripe>
                <el-table-column prop="feedback_type" label="类型" width="110" />
                <el-table-column prop="content" label="内容" min-width="180" />
                <el-table-column label="状态" width="110">
                  <template #default="{ row }">
                    <el-tag :type="feedbackStatusType(row.display_status)" effect="plain">
                      {{ row.display_status }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="local_remark" label="处理备注" min-width="180" />
                <el-table-column prop="feedback_time" label="时间" min-width="160" />
                <el-table-column label="操作" width="180" fixed="right">
                  <template #default="{ row }">
                    <div class="feedback-actions">
                      <el-button
                        v-if="row.display_status !== '已处理'"
                        size="small"
                        type="primary"
                        @click="handleFeedback(row)"
                      >
                        <CheckCircle :size="14" />
                        处理
                      </el-button>
                      <el-button size="small" @click="editFeedbackRemark(row)">
                        <PencilLine :size="14" />
                        备注
                      </el-button>
                    </div>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </div>
        </section>

        <section v-else-if="activePage === 'views'" class="page-section">
          <div class="panel">
            <div class="panel-title">
              <h3>数据库视图展示</h3>
              <p>直接展示 V_BikeStatus、V_UserRideOrder、V_StationBikeCount、V_UserCostSummary</p>
            </div>
            <el-tabs v-model="activeView" @tab-change="loadViewData">
              <el-tab-pane label="单车状态视图" name="bikeStatus" />
              <el-tab-pane label="用户骑行订单视图" name="userRideOrder" />
              <el-tab-pane label="停车点车辆统计视图" name="stationBikeCount" />
              <el-tab-pane label="用户消费统计视图" name="userCostSummary" />
              <el-tab-pane label="余额流水视图" name="balanceLog" />
              <el-tab-pane label="收费规则视图" name="chargeRule" />
              <el-tab-pane label="车辆操作日志视图" name="bikeOperationLog" />
              <el-tab-pane label="反馈维修追踪视图" name="feedbackMaintenance" />
            </el-tabs>
            <el-table :data="viewRows" stripe>
              <el-table-column
                v-for="column in viewColumns"
                :key="column"
                :prop="column"
                :label="column"
                min-width="130"
              />
            </el-table>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>

<script setup>
import { computed, defineComponent, h, onMounted, reactive, ref, watch } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import {
  BarChart3,
  Bike,
  CheckCircle,
  ClipboardList,
  Coins,
  Database,
  LogOut,
  MessageSquare,
  PencilLine,
  Plus,
  Save,
  Unlock,
  Wallet,
  WalletCards,
  Wrench
} from 'lucide-vue-next';
import { api } from './api';

const StationList = defineComponent({
  props: {
    stations: {
      type: Array,
      default: () => []
    }
  },
  setup(props) {
    return () =>
      h('div', { class: 'panel' }, [
        h('div', { class: 'panel-title' }, [h('h3', '停车点容量'), h('p', '展示当前车辆数和剩余车位')]),
        h(
          'div',
          { class: 'station-list' },
          props.stations.map((station) => {
            const percent = Math.round((station.current_bike_count / station.capacity) * 100);
            return h('div', { class: 'station-item', key: station.station_id }, [
              h('div', { class: 'station-line' }, [
                h('strong', station.station_name),
                h('span', `${station.current_bike_count}/${station.capacity}`)
              ]),
              h('div', { class: 'meter' }, [h('i', { style: { width: `${percent}%` } })]),
              h('small', station.location)
            ]);
          })
        )
      ]);
  }
});

const userMenus = [
  { key: 'ride', label: '用户用车', icon: Bike },
  { key: 'userOrders', label: '订单支付', icon: ClipboardList },
  { key: 'wallet', label: '余额充值', icon: Wallet },
  { key: 'feedback', label: '问题反馈', icon: MessageSquare }
];

const adminMenus = [
  { key: 'dashboard', label: '数据看板', icon: BarChart3 },
  { key: 'assets', label: '车辆站点', icon: Bike },
  { key: 'adminOrders', label: '订单资金', icon: Coins },
  { key: 'maintenance', label: '维修反馈', icon: Wrench },
  { key: 'views', label: '数据库视图', icon: Database }
];

const session = ref(null);
const activePage = ref('ride');
const apiMode = ref('mock');
const loading = ref(false);

const loginForm = reactive({
  role: 'user',
  phone: '13910001001',
  password: '123456'
});

const registerForm = reactive({
  username: '',
  phone: '',
  password: ''
});

const rideForm = reactive({
  startStationId: null,
  targetStationId: null,
  bikeId: null
});

const rechargeForm = reactive({
  amount: 20,
  payMethod: '微信'
});

const feedbackForm = reactive({
  feedbackType: '车辆故障',
  orderId: null,
  bikeId: null,
  content: ''
});

const addBikeForm = reactive({
  bikeCode: '',
  stationId: null,
  purchaseDate: '',
  remark: '新批次车辆入库'
});

const adminBalanceForm = reactive({
  userId: null,
  amount: 10,
  reason: '活动补贴'
});

const stations = ref([]);
const bikes = ref([]);
const bikeDrafts = reactive({});
const availableBikes = ref([]);
const users = ref([]);
const userOrders = ref([]);
const orders = ref([]);
const payments = ref([]);
const recharges = ref([]);
const balanceLogs = ref([]);
const chargeRules = ref([]);
const bikeOperations = ref([]);
const maintenance = ref([]);
const feedback = ref([]);
const feedbackLocalState = ref({});
const dashboard = ref({});
const finishStationId = ref(null);
const paymentMethods = reactive({});
const bikeFilter = ref('全部');
const activeView = ref('bikeStatus');
const viewRows = ref([]);

const currentMenus = computed(() => (session.value?.role === 'admin' ? adminMenus : userMenus));
const activeMenu = computed(() => currentMenus.value.find((item) => item.key === activePage.value));
const roleText = computed(() => (session.value?.role === 'admin' ? '管理员后台' : '用户骑行端'));
const accountName = computed(() =>
  session.value?.role === 'admin' ? session.value.account.admin_name : session.value.account.username
);
const userId = computed(() => session.value?.account?.user_id);
const userBalance = computed(() => {
  const user = session.value?.account;
  if (!user) return 0;
  return user.balance ?? 0;
});
const ongoingOrder = computed(() => userOrders.value.find((order) => order.order_status === '进行中'));
const filteredBikes = computed(() =>
  bikeFilter.value === '全部' ? bikes.value : bikes.value.filter((bike) => bike.status === bikeFilter.value)
);
const managedFeedback = computed(() =>
  feedback.value.map((item) => {
    const local = feedbackLocalState.value[item.feedback_id] || {};
    return {
      ...item,
      display_status: local.status || item.feedback_status,
      local_remark: local.remark || item.admin_reply || ''
    };
  })
);
const myFeedback = computed(() =>
  managedFeedback.value.filter((item) => !userId.value || Number(item.user_id) === Number(userId.value))
);
const metrics = computed(() => [
  { label: '用户总数', value: dashboard.value.user_count ?? 0 },
  { label: '车辆总数', value: dashboard.value.bike_count ?? 0 },
  { label: '停车点', value: dashboard.value.station_count ?? 0 },
  { label: '进行中订单', value: dashboard.value.ongoing_order_count ?? 0 },
  { label: '维修中车辆', value: dashboard.value.repair_bike_count ?? 0 },
  { label: '累计收入', value: currency(dashboard.value.total_income ?? 0) }
]);
const viewColumns = computed(() => (viewRows.value[0] ? Object.keys(viewRows.value[0]) : []));

function currency(value) {
  return `￥${Number(value || 0).toFixed(2)}`;
}

function loadFeedbackLocalState() {
  try {
    feedbackLocalState.value = JSON.parse(localStorage.getItem('bikeSharingFeedbackState') || '{}');
  } catch {
    feedbackLocalState.value = {};
  }
}

function saveFeedbackLocalState() {
  localStorage.setItem('bikeSharingFeedbackState', JSON.stringify(feedbackLocalState.value));
}

function feedbackStatusType(status) {
  if (status === '已处理') return 'success';
  if (status === '处理中') return 'warning';
  return 'info';
}

function fillDemo(role) {
  loginForm.role = role;
  if (role === 'admin') {
    loginForm.phone = '13920002001';
    loginForm.password = 'admin123';
  } else {
    loginForm.phone = '13910001001';
    loginForm.password = '123456';
  }
}

async function login() {
  loading.value = true;
  try {
    const result = await api.post('/auth/login', loginForm);
    session.value = result;
    activePage.value = result.role === 'admin' ? 'dashboard' : 'ride';
    await refreshAll();
    ElMessage.success('登录成功');
  } catch (error) {
    ElMessage.error(error.message);
  } finally {
    loading.value = false;
  }
}

function logout() {
  session.value = null;
  activePage.value = 'ride';
}

async function register() {
  if (!registerForm.username || !registerForm.phone || !registerForm.password) {
    ElMessage.warning('请填写完整注册信息');
    return;
  }
  try {
    await api.post('/auth/register', registerForm);
    loginForm.role = 'user';
    loginForm.phone = registerForm.phone;
    loginForm.password = registerForm.password;
    registerForm.username = '';
    registerForm.phone = '';
    registerForm.password = '';
    ElMessage.success('用户创建成功，可以登录');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function refreshAll() {
  await loadHealth();
  await Promise.all([
    loadStations(),
    loadBikes(),
    loadOrders(),
    loadPayments(),
    loadRecharges(),
    loadBalanceLogs(),
    loadChargeRules(),
    loadBikeOperations(),
    loadMaintenance(),
    loadFeedback()
  ]);
  if (session.value?.role === 'admin') {
    await loadUsers();
    dashboard.value = await api.get('/dashboard');
    await loadViewData();
  }
  if (session.value?.role === 'user') {
    await loadCurrentUser();
    await loadUserOrders();
  }
}

async function loadHealth() {
  const result = await api.get('/health');
  apiMode.value = result.mode;
}

async function loadStations() {
  stations.value = await api.get('/stations');
}

async function loadBikes() {
  bikes.value = await api.get('/bikes');
  syncBikeDrafts();
}

async function loadCurrentUser() {
  if (!userId.value) return;
  const user = await api.get(`/users/${userId.value}`);
  if (user && session.value?.account) {
    session.value.account = user;
  }
}

async function loadUsers() {
  users.value = await api.get('/users');
}

async function loadOrders() {
  orders.value = await api.get('/orders');
}

async function loadPayments() {
  payments.value = await api.get('/payments');
}

async function loadRecharges() {
  recharges.value = await api.get('/recharges');
}

async function loadBalanceLogs() {
  balanceLogs.value = await api.get('/balance-logs');
}

async function loadChargeRules() {
  chargeRules.value = await api.get('/charge-rules');
}

async function loadBikeOperations() {
  bikeOperations.value = await api.get('/bike-operations');
}

async function loadMaintenance() {
  maintenance.value = await api.get('/maintenance');
}

async function loadFeedback() {
  feedback.value = await api.get('/feedback');
}

async function loadUserOrders() {
  if (!userId.value) return;
  userOrders.value = await api.get(`/users/${userId.value}/orders`);
  for (const order of userOrders.value) {
    paymentMethods[order.order_id] ||= '余额';
  }
}

async function loadAvailableBikes() {
  rideForm.bikeId = null;
  if (!rideForm.startStationId) {
    availableBikes.value = [];
    return;
  }
  availableBikes.value = await api.get(`/stations/${rideForm.startStationId}/bikes`);
}

function syncBikeDrafts() {
  for (const bike of bikes.value) {
    const draft = bikeDrafts[bike.bike_id];
    if (!draft) {
      bikeDrafts[bike.bike_id] = {
        newStatus: bike.status === '使用中' ? '空闲' : bike.status,
        stationId: bike.current_station_id || null,
        remark: ''
      };
    } else if (!draft.dirty) {
      draft.newStatus = bike.status === '使用中' ? '空闲' : bike.status;
      draft.stationId = bike.current_station_id || null;
      draft.remark = '';
    }
  }
}

function bikeDraft(row) {
  if (!bikeDrafts[row.bike_id]) {
    bikeDrafts[row.bike_id] = {
      newStatus: row.status === '使用中' ? '空闲' : row.status,
      stationId: row.current_station_id || null,
      remark: ''
    };
  }
  return bikeDrafts[row.bike_id];
}

function hasOngoingBikeOrder(row) {
  return orders.value.some((order) => order.bike_code === row.bike_code && order.order_status === '进行中');
}

function isStationFullForBike(station, row) {
  const currentStationId = Number(row.current_station_id);
  return station.current_bike_count >= station.capacity && Number(station.station_id) !== currentStationId;
}

function adminId() {
  return session.value?.role === 'admin' ? session.value.account.admin_id : null;
}

async function addBike() {
  if (!addBikeForm.bikeCode.trim() || !addBikeForm.stationId) {
    ElMessage.warning('请填写车辆编号并选择投放停车点');
    return;
  }
  try {
    await api.post('/bikes', {
      bikeCode: addBikeForm.bikeCode.trim(),
      stationId: addBikeForm.stationId,
      purchaseDate: addBikeForm.purchaseDate || null,
      adminId: adminId(),
      remark: addBikeForm.remark || null
    });
    addBikeForm.bikeCode = '';
    addBikeForm.stationId = null;
    addBikeForm.purchaseDate = '';
    addBikeForm.remark = '新批次车辆入库';
    await refreshAll();
    ElMessage.success('新车辆已入库');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function saveBikeStatus(row) {
  const draft = bikeDraft(row);
  if (hasOngoingBikeOrder(row)) {
    ElMessage.warning('进行中订单车辆不能直接调整状态');
    return;
  }
  if (draft.newStatus === '空闲' && !draft.stationId) {
    ElMessage.warning('调整为空闲时必须选择停车点');
    return;
  }
  try {
    await api.post('/bikes/status', {
      bikeId: row.bike_id,
      newStatus: draft.newStatus,
      stationId: draft.newStatus === '空闲' ? draft.stationId : null,
      adminId: adminId(),
      remark: draft.remark || '管理员手动调整状态'
    });
    delete bikeDrafts[row.bike_id];
    await refreshAll();
    ElMessage.success('车辆状态已更新');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function startRide() {
  if (!rideForm.startStationId || !rideForm.targetStationId || !rideForm.bikeId) {
    ElMessage.warning('请选择出发点、目的地和单车');
    return;
  }
  loading.value = true;
  try {
    await api.post('/rides/start', {
      userId: userId.value,
      bikeId: rideForm.bikeId,
      targetStationId: rideForm.targetStationId
    });
    await refreshAll();
    ElMessage.success('开锁成功，骑行已开始');
  } catch (error) {
    ElMessage.error(error.message);
  } finally {
    loading.value = false;
  }
}

async function finishRide() {
  if (!ongoingOrder.value || !finishStationId.value) {
    ElMessage.warning('请选择实际还车点');
    return;
  }
  try {
    await api.post('/rides/finish', {
      orderId: ongoingOrder.value.order_id,
      endStationId: finishStationId.value
    });
    finishStationId.value = null;
    await refreshAll();
    activePage.value = 'userOrders';
    ElMessage.success('还车成功，请完成支付');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function cancelRide() {
  if (!ongoingOrder.value) return;
  try {
    const result = await ElMessageBox.prompt('请输入取消原因', '取消订单', {
      confirmButtonText: '确认取消',
      cancelButtonText: '返回',
      inputValue: '用户主动取消'
    });
    await api.post('/rides/cancel', {
      orderId: ongoingOrder.value.order_id,
      cancelReason: result.value
    });
    await refreshAll();
    ElMessage.success('订单已取消');
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '操作取消');
    }
  }
}

function isPaid(orderId) {
  return payments.value.some((payment) => Number(payment.order_id) === Number(orderId) && ['支付成功', '已退款'].includes(payment.pay_status));
}

async function payOrder(order) {
  try {
    await api.post('/payments', {
      orderId: order.order_id,
      payMethod: paymentMethods[order.order_id] || '余额'
    });
    await refreshAll();
    ElMessage.success('支付成功');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function refundPayment(row) {
  try {
    const result = await ElMessageBox.prompt('请输入退款原因', '订单退款', {
      confirmButtonText: '确认退款',
      cancelButtonText: '取消',
      inputValue: '用户反馈扣费异常'
    });
    await api.post('/payments/refund', {
      paymentId: row.payment_id,
      refundReason: result.value
    });
    await refreshAll();
    ElMessage.success('退款完成');
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '操作取消');
    }
  }
}

async function recharge() {
  try {
    await api.post('/recharges', {
      userId: userId.value,
      amount: rechargeForm.amount,
      payMethod: rechargeForm.payMethod
    });
    if (session.value?.account) {
      session.value.account.balance = Number(session.value.account.balance || 0) + Number(rechargeForm.amount);
    }
    await refreshAll();
    ElMessage.success('充值成功');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function adminAddBalance() {
  if (!adminBalanceForm.userId || !adminBalanceForm.amount || !adminBalanceForm.reason.trim()) {
    ElMessage.warning('请选择用户、填写金额和原因');
    return;
  }
  try {
    await api.post('/admin/users/balance', {
      adminId: adminId(),
      userId: adminBalanceForm.userId,
      amount: adminBalanceForm.amount,
      reason: adminBalanceForm.reason.trim()
    });
    adminBalanceForm.amount = 10;
    adminBalanceForm.reason = '活动补贴';
    await refreshAll();
    ElMessage.success('用户余额已增加');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function submitFeedback() {
  if (!feedbackForm.content.trim()) {
    ElMessage.warning('请填写问题描述');
    return;
  }
  try {
    await api.post('/feedback', {
      userId: userId.value,
      orderId: feedbackForm.orderId,
      bikeId: feedbackForm.bikeId,
      feedbackType: feedbackForm.feedbackType,
      content: feedbackForm.content
    });

    feedbackForm.orderId = null;
    feedbackForm.bikeId = null;
    feedbackForm.content = '';
    await refreshAll();
    ElMessage.success('反馈已提交');
  } catch (error) {
    ElMessage.error(error.message);
  }
}

async function handleFeedback(row) {
  try {
    const result = await ElMessageBox.prompt('请输入处理备注', '处理反馈', {
      confirmButtonText: '标记已处理',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputValue: row.local_remark || row.admin_reply || '已联系用户并完成处理',
      inputPattern: /\S+/,
      inputErrorMessage: '处理备注不能为空'
    });

    await api.post('/feedback/handle', {
      feedbackId: row.feedback_id,
      adminId: adminId(),
      adminReply: result.value.trim(),
      feedbackStatus: '已处理'
    });

    await loadFeedback();
    ElMessage.success('反馈已处理');
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '操作取消');
    }
  }
}
async function editFeedbackRemark(row) {
  try {
    const result = await ElMessageBox.prompt('请输入备注内容', '反馈备注', {
      confirmButtonText: '保存备注',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputValue: row.local_remark || row.admin_reply || '',
      inputPattern: /\S+/,
      inputErrorMessage: '备注不能为空'
    });

    await api.post('/feedback/handle', {
      feedbackId: row.feedback_id,
      adminId: adminId(),
      adminReply: result.value.trim(),
      feedbackStatus: row.feedback_status || row.display_status || '处理中'
    });

    await loadFeedback();
    ElMessage.success('备注已保存');
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '操作取消');
    }
  }
}

async function completeMaintenance(row) {
  try {
    const result = await ElMessageBox.prompt('请输入维修结果', '完成维修', {
      confirmButtonText: '完成',
      cancelButtonText: '取消',
      inputValue: '已完成维修，车辆恢复正常'
    });
    const options = stations.value
      .filter((station) => station.current_bike_count < station.capacity)
      .map((station) => `${station.station_id} - ${station.station_name}`)
      .join('；');
    const stationResult = await ElMessageBox.prompt(`请输入维修后停放停车点ID：${options}`, '选择停车点', {
      confirmButtonText: '确认',
      cancelButtonText: '取消',
      inputValue: String(stations.value.find((station) => station.current_bike_count < station.capacity)?.station_id || '')
    });
    const stationId = Number(stationResult.value);
    if (!stationId) {
      ElMessage.warning('请选择有效停车点');
      return;
    }
    await api.post('/maintenance/finish', {
      maintenanceId: row.maintenance_id,
      repairResult: result.value,
      cost: 10,
      newBikeStatus: '空闲',
      repairStationId: stationId
    });
    await refreshAll();
    ElMessage.success('维修记录已完成');
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '操作取消');
    }
  }
}

async function loadViewData() {
  if (session.value?.role !== 'admin') return;
  viewRows.value = await api.get(`/views/${activeView.value}`);
}

watch(activePage, async (page) => {
  if (!session.value) return;
  if (page === 'ride') {
    await loadStations();
    await loadUserOrders();
  }
  if (page === 'assets') {
    await Promise.all([loadStations(), loadBikes(), loadOrders(), loadBikeOperations(), loadMaintenance()]);
  }
  if (page === 'adminOrders') {
    await Promise.all([loadUsers(), loadPayments(), loadRecharges(), loadBalanceLogs(), loadChargeRules()]);
  }
  if (page === 'views') {
    await loadViewData();
  }
});

onMounted(async () => {
  loadFeedbackLocalState();
  try {
    await loadHealth();
  } catch {
    apiMode.value = 'offline';
  }
});
</script>
