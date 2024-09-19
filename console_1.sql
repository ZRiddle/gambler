

-- Inspect open bets
select
    e.name, round(max(t.total_bet_amount), 2) bet_amt, round(sum(b.bet_amount), 2) amt,
    round(sum(b.to_win), 2) w,
    l.market market, l.name name, l.period p, l.value val, max(b.odds) odds,
    count(1) num_bets, max(e.start_date) start_date, max(e.league), max(b.book_id) book_id
from bet b
    left join (
        select bet.event_id, sum(bet.bet_amount) total_bet_amount
        from bet where status = 'SUCCESS' and is_winner is null and alert_id > 0
                 group by event_id
    ) t on b.event_id = t.event_id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join main.line l on b.line_id = l.id
    left join pod_alert p on b.alert_id = p.id
where status = 'SUCCESS' and b.is_winner is null and bet_amount > 5
    and alert_id > 0
group by
    e.name, l.market, l.name, l.value, l.period
having amt > 0
order by total_bet_amount desc, e.name, l.period, l.market, l.name, val
;





-- update bet
-- set max_bet = 10000
-- where id in (
--     select
--          b.id
--      from
--          bet b
--              left join line l on b.line_id = l.id
--              left join event e on b.event_id = e.id
--      where
--            b.book_id = 7
--        and l.period = 'Game'
--        and e.league = 'MLB'
--        and b.status = 'SUCCESS'
--        and b.max_bet is NULL
--        and l.market = 'MoneyLine'
--      )
--
-- ;

-- select *
-- from bet
-- where status = 'SUCCESS'
-- and is_winner is null
-- order by 1
-- ;

-- update bet
-- set status = 'FAIL'
-- where id in (157549,
-- 159545
-- );





-- Check on profit
select
    s.name,
--     CASE
--         WHEN p.market in ('Total', 'Spread', 'MoneyLine') THEN p.market
--         WHEN p.market like '%Total -%' THEN 'Team Total'
--         ELSE p.market
--     END market_grp,
    CASE
        WHEN p.bet_limit < 1500 THEN '<1500'
        WHEN p.bet_limit < 2000 THEN '<2000'
        WHEN p.bet_limit < 2500 THEN '<2500'
        WHEN p.bet_limit < 3000 THEN '<3000'
        ELSE '<9999' END limit_group,
--     CASE
--         WHEN l.last_odds < 0 THEN '0 (-100 below)'
--         WHEN l.last_odds < 150 THEN '100-150'
--         WHEN l.last_odds < 150-200 THEN '150-200'
--         WHEN l.last_odds < 300 THEN '200-300'
--         ELSE '300+' END odds_group,
--     event_name like outcome||'%' is_home_team,
    round(sum(b.win_amount - b.bet_amount), 2) net_profit,
    cast(round(sum(b.win_amount)/sum(b.bet_amount)*100 - 100, 2) as text) || '%' ROI,
    count(1) num_bets,
    sum(case when b.is_winner then 1 else 0 end) num_wins,
    round(sum(b.bet_amount), 2) total_bet_amount
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
--   and p.bet_limit >= 1500
  and b.is_winner is not null
--   and e.league not in ('NHL', 'NBA', 'NFL')
--   and e.league in ('UEFA EURO')
  and b.alert_id > 0
  and b.created_at > datetime('now', '-5 day')
--   and e.sport_id = 1
  and b.book_id in (6)
group by
--     book.name,
    s.name
--     odds_group
    ,limit_group
--     ,market_grp
--     ,is_home_team
having
    count(1) > 1
order by
    1,2,3, 4
    --sum(b.win_amount)/sum(b.bet_amount) desc
;




-- Check on profit
select
--     CASE WHEN book.name = 'SBetting' THEN 'BetOnline' ELSE book.name END book_name,
    s.name,
--     CASE
--         WHEN p.market in ('Total', 'Spread', 'MoneyLine') THEN p.market
--         WHEN p.market like '%Total -%' THEN 'Team Total'
--         ELSE p.market END market_grp,
--     l.period,
--     e.league,
--     CASE
--         WHEN p.bet_limit < 1000 THEN '0'
--         WHEN p.bet_limit < 2000 THEN '1'
--         WHEN p.bet_limit < 3000 THEN '2'
--         WHEN p.bet_limit < 4000 THEN '3'
--         WHEN p.bet_limit < 5000 THEN '4'
--         WHEN p.bet_limit < 6000 THEN '5'
--         ELSE '9' END limit_group,
    cast(round(sum(b.win_amount)/sum(b.bet_amount)*100 - 100, 2) as text) || '%' ROI,
    round(sum(b.win_amount - b.bet_amount), 2) net_profit,
    count(1) num_bets,
    sum(case when b.is_winner then 1 else 0 end) num_wins,
    round(sum(b.bet_amount), 2) bet_amt
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
  and b.is_winner is not null
  --and p.market is not null
--   and b.odds > 450
--   and cast(p.points as float) = cast(l.value as float)
  and b.alert_id > 0
  and b.book_id in (3, 7)
--   and b.account_id = 5
--   and b.bet_amount <= 1.5
--   and l.last_odds*1.0/p.no_vig_price - 1 < 0.10
--   and p.bet_limit >= 1500
--   and s.name in ('Basketball')
--   and p.market in ('MoneyLine', 'Spread')
  and b.created_at > datetime('now', '-20 day')
group by
--     book_name,
--     l.period,
    s.name
--     ,market_grp
--     ,e.league
--     ,limit_group
-- having
--     count(1) > 10
order by 1,2,3,  net_profit desc,
    sum(b.win_amount)/sum(b.bet_amount) desc;


-----------------------------------------
-----------------------------------------
-- Check leagues
select
    s.name,
    e.league,
--     p.market,
    '$' || printf("%,d", cast(sum(b.win_amount - b.bet_amount) as int)) profit,
    count(1) num_bets,
    sum(case when b.is_winner then 1 else 0 end) num_wins,
    cast(round(sum(b.win_amount)/sum(b.bet_amount)*100 - 100, 2) as text) || '%' ROI,
    round(sum(b.bet_amount), 0) total_bet_amount
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
  and b.is_winner is not null
  and p.market is not null
--   and b.odds < 450
--   and cast(p.points as float) = cast(l.value as float)
  and b.alert_id > 0
  and bet_amount > 5
--   and p.bet_limit > 0
  and b.book_id in (3, 7)
--   and b.bet_amount >= 700
--   and b.book_id = 1
--   and l.last_odds*1.0/p.no_vig_price - 1 < 0.10
  and b.created_at > '2024-08-28'
  --and s.name in ('Soccer', 'Basketball')
group by
    s.name,
    e.league
--     ,p.market
having
    count(1) > 1
--     and (sum(b.win_amount - b.bet_amount) > 2000 or sum(b.win_amount - b.bet_amount) < -2000)
order by
    sum(b.win_amount - b.bet_amount) desc;
-----------------------------------------
-----------------------------------------

select *
from pod_alert
where id = 938763
;


----------------------------------
-- delete future games to re-import
delete from event where id in (
select e.id
from event e left join bet b on e.id = b.event_id
where b.id is null -- keep events linked to bets
    and e.start_date > datetime('now', '+0 hour')
)
;
----------------------------------


-- Check on arbs
select sum(win_amount - bet_amount) profit,
       sum(bet_amount) total_bet_amount,
       sum(win_amount - bet_amount) / sum(bet_amount) avg_arb_rate
from bet
    where alert_id = 0
      and is_winner is not null
    and id not in (17115, 17114, 17111, 17110, 15495)
;

-- All arbs by date
select e.name, b.book_id book, is_winner win, b.status,
       bet_amount amt, win_amount, *
 from bet b
     left join event e on b.event_id = e.id
     left join line l on b.line_id = l.id
 where
     alert_id = 0
    --and e.name = 'Farjestad vs Frolunda'
 order by amt desc --b.created_at desc
;


/*
 Clear out old events

select count(1) from bet;

delete from bet
where
 (status in ('FAIL', 'REQUEST_FAILED', 'FAILED'))
 AND is_winner is null
 AND created_at < datetime('now', '-1 hour')
 ;
 select count(1) from bet;

-- Clear out old or bad events
select count(1) from event;

delete from event where name is null;
delete from event where id in (
select e.id
from event e left join bet b on e.id = b.event_id
where b.id is null -- keep events linked to bets
    and e.start_date < datetime('now', '-6 hour')
)
 select count(1) from event;
;

select count(1) from line;

delete from line where id in (
select l.id
from line l
    left join bet b on l.id = b.line_id
    left join main.event e on e.id = l.event_id
where b.id is null -- keep events linked to bets
and (
    e.start_date < datetime('now', '-1 hour')
    OR e.start_date is null -- delete if event is already deleted
))
;
 select count(1) from line;


-- Clear out old alerts
select count(1) from pod_alert;

delete from pod_alert where id in (
select p.id
from pod_alert p
    left join bet b on p.id = b.alert_id
where
   b.id is null
   and p.created_at < datetime('now', '-1 hour')
)
select count(1) from pod_alert;

 */

select
    book.name,
    s.name,
    p.market,
    l.last_odds,
    p.no_vig_price,
    l.last_odds*1.0/p.no_vig_price - 1 lift
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
  and b.is_winner is not null
  and p.market is not null
  and b.odds < 350
  and b.book_id = 4
--   and b.created_at > datetime('now', '-1 day')
order by lift desc
;



-- Inspect failed bets
select *
from bet
where status = 'FAIL'
order by created_at desc
;


-- delete from pod_alert
-- where id = (select max(id) from pod_alert where pod_id is not null)
-- ;


-- INSERT INTO bet
--     (book_id, event_id, line_id, alert_id, bet_amount,
--      to_win, odds, status, bet_id, ref_id, win_amount, created_at)
-- VALUES
--     (3,  -- book_id
--      147814, -- event_id
--      874221, -- line_id - lookup?
--      0,
--      500, -- amount
--      454.44, -- to_win - can compute from odds and amount
--      -110, -- odds
--      'SUCCESS',
--      '770268814', -- ref id
--      '770268814', -- ref id
--      0, -- win_amount
--      datetime('now')
--     );


select
    e.start_date, p.event_name, e.name,
       l.period, l.market, p.points, l.value,
      p.no_vig_price, l.last_odds,
      1.0*l.last_odds/p.no_vig_price lift,
      b.win_amount - b.bet_amount profit,
       *
from bet b
    left join event e on e.id = b.event_id
    left join line l on l.id = b.line_id
left join pod_alert p on p.id = b.alert_id
where
    b.status = 'SUCCESS'
    and b.book_id = 1
  and e.sport_id = 1
    and b.created_at > datetime('now', '-1 day')
    and b.bet_amount > 100
order by
    1.0*l.last_odds/p.no_vig_price desc
    --by e.start_date desc
;

-- Inspect event lines
select *
from line l left join event e on l.event_id = e.id
where l.book_id = 4
and e.name like '%Leksands%'
;


-- Inspect bets lines
select e.name, b.status, b.is_winner, l.period, e.league, *
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
where b.is_winner is not null
    --and b.book_id = 1
--     and e.name like '%wales%'
order by b.id desc
;



select *
from bet
order by 1 desc
;


-- Search for event name mismatches
select datetime('now'), *
from event
-- where name like '%newcastle%'
where event.sport_id = 3
    and start_date > datetime('now')  --, '-1 day')
--     and name like '%phila%'
    and league not like '%nba%'
order by sport_id, start_date, name
;



select *
from pod_alert
where event_name like '%tenn%'
order by 1 desc
;



select *
from event
where nitro_link is not null
order by 1
;

select *
from event
where team2_id = 25574 or team1_id = 25574
order by 1 desc
;

select * from bet where book_id = 6
order by 1 desc
;

select *
from team where id = 25574
;
-- delete
-- from event
-- where team2_id = 25574 or team1_id = 25574


select count(1) from bet;

select count(1) from line;
-- 68585

select *
from event
where betus_link is not null
order by 1 desc
;


select e.name, b.*
from bet b left join event e on b.event_id = e.id
where bet_id is not null
 and status = 'SUCCESS'
and is_winner is null
and book_id = 1
order by 1 desc
;


select *, event_name like outcome||'%' is_home_team
from pod_alert
where event_name like '%alva%'
and market = 'Spread'
order by 1 desc
;



-- Check on profit
select
    book.name,
    s.name,
    p.market,
    event_name like outcome||'%' is_home_team,
    count(1) num_bets,
    sum(case when b.is_winner then 1 else 0 end) num_wins,
    cast(round(sum(b.win_amount)/sum(b.bet_amount)*100 - 100, 2) as text) || '%' ROI,
    round(sum(b.bet_amount), 2) total_bet_amount,
    round(sum(b.win_amount - b.bet_amount), 2) net_profit
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
  and b.is_winner is not null
  --and p.market is not null
  --and b.odds < 450
--   and cast(p.points as float) = cast(l.value as float)
  and b.alert_id > 0
  and p.bet_limit > 0
--   and p.market like '%spread%'
--   and s.name = 'Soccer'
--   and b.book_id = 6
--   and l.last_odds*1.0/p.no_vig_price - 1 < 0.10
  and b.created_at > datetime('now', '-30 day')
group by
--     book.name,
    s.name
    ,p.market
--     ,is_home_team
having
    count(1) > 0
order by
    --1,2,3, 4
    sum(b.win_amount)/sum(b.bet_amount) desc;





select *
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
where b.book_id = 6
order by 1 desc
;


select *
from bet b left join pod_alert p on b.alert_id = p.id
order by 1 desc
;


-- Find most profitable games
select
    e.league,
    max(s.name) sport,
    count(1) num_bets,
    round(sum(win_amount) - sum(b.bet_amount), 0) profit,
    round(sum(b.bet_amount), 0) total_bet_amount,
    round(sum(win_amount), 0) win_amount
    from bet b
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join main.line l on b.line_id = l.id
    left join pod_alert p on b.alert_id = p.id
where status = 'SUCCESS' and b.is_winner is not null and bet_amount > 0
    --and alert_id > 0
group by
    e.league
having num_bets > 10
order by profit desc--, l.period, l.market, l.name, val
;



-- Bet Limits by league and bet limit
select
    e.league,
    l.market,
--     max(p.bet_limit) max_bet_limit,
    round(sum(win_amount) - sum(b.bet_amount), 0) profit,
    max(b.bet_amount) max_bet_amount,
    count(1) num_bets,
--     (sum(win_amount) - sum(b.bet_amount))/570 perc_profit,
    (sum(win_amount) - sum(b.bet_amount))/sum(b.bet_amount) ROI
from bet b
    left join (
        select bet.event_id, sum(bet.bet_amount) total_bet_amount
        from bet where status = 'SUCCESS' and is_winner is null and alert_id > 0
                 group by event_id
    ) t on b.event_id = t.event_id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join main.line l on b.line_id = l.id
    left join pod_alert p on b.alert_id = p.id
where status = 'SUCCESS'
  and b.is_winner is not null
  and b.book_id in (4)
  and alert_id > 0
  and b.created_at > datetime('now', '-7 day')
group by
    e.league
, l.market
order by
    --max_bet_amount desc
    abs(profit) desc
;





-- look for bad bets
select b.id, b.status, *
from line l
    left join bet b on l.id = b.line_id
    left join event e on l.event_id = e.id
where b.status = 'SUCCESS'
    and is_winner is null
order by created_at
;



-- Profit by week

-----------------------------------------
-- Check leagues
select
    strftime('%W', b.created_at) week_num,
    min(strftime('%Y-%m-%d', b.created_at)) week_start,
--     p.market,
    '$' || printf("%,d", cast(sum(b.win_amount - b.bet_amount) as int)) profit,
    count(1) num_bets,
    sum(case when b.is_winner then 1 else 0 end) num_wins,
    cast(round(sum(b.win_amount)/sum(b.bet_amount)*100 - 100, 2) as text) || '%' ROI,
    round(sum(b.bet_amount), 0) total_bet_amount
from bet b
    left join line l on b.line_id = l.id
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join book on b.book_id = book.id
    left join pod_alert p on b.alert_id = p.id

where b.status = 'SUCCESS'
  and b.is_winner is not null
group by
    week_num
order by 1

-----------------------------------------


