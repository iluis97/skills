# 设计讨论表达样例

以订单状态机为例，展示如何从一个业务问题引出下一个设计决定。以下场景均为推演。

假设你在做一家网上书店的订单系统。读者下单买了一本书，希望随时能看到订单进度，商家也要知道哪些订单可以发货。

书店有几条约定。

- 订单待支付时，读者可以取消。下单后 30 分钟仍未收到付款确认，书店自动取消订单。
- 书店确认收款后才能安排发货。已取消的订单不再发货，即使后来收到了付款通知。
- 商家发货后，读者确认收货，这笔订单就完成了。

现在看一笔刚好卡在付款期限上的订单。读者在最后几秒付了款，支付通知却晚到了几秒，系统已经取消了订单。

**怎样防止一条迟到的付款通知把已取消的订单送进发货列表？**

## 一、先从业务流程推导状态

先看订单走到哪一步，商家才可以发货。

```mermaid
stateDiagram-v2
    [*] --> 待支付: 创建订单
    待支付 --> 待发货: 支付成功
    待发货 --> 待收货: 商家发货
    待收货 --> 已完成: 确认收货
    待支付 --> 已取消: 用户取消
    待支付 --> 已取消: 30 分钟未收到付款确认
```

**已取消的订单没有通往待发货的箭头。** 代码能守住这条规则吗？

## 二、为什么状态枚举还不够？

枚举只能限制状态的取值，不能阻止代码直接把订单改成任意状态。

```java
public void paySuccess(Order order) {
    order.setStatus(OrderStatus.PENDING_SHIPMENT);
}

public void cancel(Order order) {
    order.setStatus(OrderStatus.CANCELLED);
}
```

回到那笔买书的订单。超时任务先执行了 `cancel()`，随后支付回调执行 `paySuccess()`。这两个值都符合枚举定义，商家却看到了本该关闭的订单。

## 三、最简单的状态机应该怎么写？

让订单自己负责状态迁移，外部只能调用业务动作。

```java
public void paySuccess() {
    checkStatus(OrderStatus.PENDING_PAYMENT);
    status = OrderStatus.PENDING_SHIPMENT;
}

public void cancel() {
    checkStatus(OrderStatus.PENDING_PAYMENT);
    status = OrderStatus.CANCELLED;
}
```

`checkStatus` 在状态不符时抛出异常。再试一次，取消后调用 `paySuccess()` 会被拒绝，订单保持已取消。

谁来判断订单是否真的超时？

```mermaid
flowchart TD
    U[用户有权取消] --> C[调用 cancel 方法]
    T[超时任务] --> D{已到支付期限？}
    D -->|否| S[跳过]
    D -->|是| C
    C --> P{订单仍待支付？}
    P -->|是| A[已取消]
    P -->|否| R[拒绝取消]
```

以后增加客服取消入口，只需补上客服权限检查，就能复用订单的状态规则。

## 四、规则变多后，怎么避免遗漏？

用业务方法很容易读懂单个动作。要检查所有状态下能否取消，逐个翻方法就容易漏掉一处。

可以用一张迁移表集中查看规则。以下 Java 17 片段省略枚举和静态导入，入口已校验权限和期限。

```java
private record Key(OrderStatus state, OrderEvent event) {}

private static final Map<Key, OrderStatus> RULES = Map.of(
    new Key(PENDING_PAYMENT, PAY_SUCCESS), PENDING_SHIPMENT,
    new Key(PENDING_PAYMENT, USER_CANCEL), CANCELLED,
    new Key(PENDING_PAYMENT, PAYMENT_TIMEOUT), CANCELLED,
    new Key(PENDING_SHIPMENT, SHIP), SHIPPED,
    new Key(SHIPPED, CONFIRM_RECEIPT), COMPLETED
);

static OrderStatus transition(OrderStatus status, OrderEvent event) {
    OrderStatus next = RULES.get(new Key(status, event));
    if (next == null) throw new IllegalStateException("非法状态迁移");
    return next;
}
```

| 要解决的问题 | 优先考虑 | 代价 |
| --- | --- | --- |
| 读懂少量动作及其条件 | 订单业务方法 | 跨动作核对时要翻多个方法 |
| 集中核对大量同类规则 | 迁移表 | 金额、权限等条件需要另行表达 |

当前只有五条迁移，我会先用业务方法。可无论选哪种，两个请求同时通过校验怎么办？

## 五、两次校验都通过，为什么订单还是被误关了？

```mermaid
sequenceDiagram
    participant P as 支付回调
    participant DB as 订单库
    participant T as 超时任务
    P->>DB: 读取待支付
    T->>DB: 读取待支付
    P->>DB: 更新为待发货
    T->>DB: 按旧判断写入已取消
    Note over DB: 待发货被覆盖
```

**两条写入路径都要在更新时检查原状态。**

```sql
UPDATE orders
SET status = 'PENDING_SHIPMENT'
WHERE id = :id AND status = 'PENDING_PAYMENT';

-- 超时任务还要核对支付期限
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :id AND status = 'PENDING_PAYMENT'
  AND expire_at <= CURRENT_TIMESTAMP;
```

| 重放场景 | 支付更新 | 超时更新 | 最终状态 |
| --- | --- | --- | --- |
| 支付先提交 | 1 行 | 0 行 | 待发货 |
| 到期仍未支付 | 未发生 | 1 行 | 已取消 |
| 超时先提交，扣款通知迟到 | 0 行 | 1 行 | 已取消，需核对扣款 |

更新 0 行时重读订单。最后一种情况里，即使拒绝了状态迁移，也要处理已经发生的扣款。

## 六、订单已取消，谁负责把钱退回去？

假设已确认扣款的迟到支付需要原路退款。

```mermaid
flowchart TD
    P[支付渠道] -->|扣款通知或退款回调| S[支付服务]
    S -->|查询履约状态| O[订单服务]
    S -->|已取消且已扣款时登记退款，回调后更新| R[(退款任务表)]
    R -->|待处理任务| W[支付服务内的退款执行器]
    W -->|按退款单号申请或查询| P
```

订单是否继续履约和钱是否已退回可以独立变化。分开记录后，退款失败也不会让订单重新进入发货流程。

### 渠道已受理，能显示退款成功吗？

```mermaid
sequenceDiagram
    participant S as 支付服务
    participant P as 支付渠道
    S->>P: 申请退款 R17
    P-->>S: 已受理 R17
    Note over S: 保持退款中
    alt 收到成功回调
        P-->>S: R17 退款成功
        S->>S: 验签并核对单号与金额后记为成功
    else 超时未收到回调
        S->>P: 查询 R17
        P-->>S: 仍在处理
        Note over S: 保留原单，稍后再核对
    end
```

本例每笔扣款只允许一次全额退款，任务表对支付流水号设唯一约束。重复推送同一笔扣款并丢弃首次退款回调，预期只有一张退款单，查到成功后再更新结果。

**判断异步操作是否完成，要看哪一方能提供最终结果。**

## 留一个真实的需求变化

如果用户支付后、商家发货前可以取消订单，退款还可能失败，你会把退款状态放进订单状态，还是单独建退款状态机？
